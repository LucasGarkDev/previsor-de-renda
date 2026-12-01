"""Testes mínimos e não destrutivos da API de previsão (modelo híbrido).

Executar a partir de tcc-previsor-renda/:
    python -m unittest discover -s backend/tests -t . -v

Requer os artefatos em models/ (mincer_hybrid_v1.pkl, catboost_residual_v1.cbm,
smearing_hybrid_v1.pkl). Os testes que dependem da base V3 local são ignorados
quando data/processed/v3/train.parquet não existe.
"""

from __future__ import annotations

import copy
import json
import math
import unittest
from pathlib import Path

import pandas as pd
from fastapi.testclient import TestClient

from backend.app.core.feature_builder import (
    GRAU_FREQUENTADO_MAP,
    POSICAO_OCUPACAO_MAP,
    RACA_COR_MAP,
    build_model_features,
)
from backend.app.main import app
from backend.app.schemas.predict import PredictInput
from backend.app.services.model_loader import ModelLoader

ROOT = Path(__file__).resolve().parents[2]
SAMPLE_REQUEST = json.loads((ROOT / "sample_request.json").read_text(encoding="utf-8"))
TRAIN_PATH = ROOT / "data" / "processed" / "v3" / "train.parquet"
MINCER_COLUMNS = ["anos_estudo", "experiencia_aprox", "idade_quadrado", "sexo", "regiao", "possui_carteira_assinada"]


class PredictEndpointTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)

    def payload(self, **overrides):
        data = copy.deepcopy(SAMPLE_REQUEST)
        data.update(overrides)
        return data

    def test_health(self):
        response = self.client.get("/health")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "ok"})

    def test_requisicao_valida_retorna_previsao_monetaria_finita(self):
        response = self.client.post("/predict", json=self.payload())
        self.assertEqual(response.status_code, 200, response.text)
        body = response.json()
        self.assertEqual(set(body), {"renda_estimada", "intervalo_provavel", "erro_medio_modelo", "observacao"})
        renda = body["renda_estimada"]
        self.assertTrue(math.isfinite(renda))
        self.assertGreater(renda, 0)
        self.assertLessEqual(body["intervalo_provavel"]["min"], renda)
        self.assertGreaterEqual(body["intervalo_provavel"]["max"], renda)

    def test_idade_fora_do_intervalo_retorna_422(self):
        response = self.client.post("/predict", json=self.payload(idade=10))
        self.assertEqual(response.status_code, 422)

    def test_campo_obrigatorio_ausente_retorna_422(self):
        data = self.payload()
        del data["anos_estudo"]
        response = self.client.post("/predict", json=data)
        self.assertEqual(response.status_code, 422)

    def test_categoria_invalida_retorna_422(self):
        response = self.client.post("/predict", json=self.payload(raca_cor="desconhecida"))
        self.assertEqual(response.status_code, 422)

    def test_uf_inexistente_retorna_422(self):
        response = self.client.post("/predict", json=self.payload(sigla_uf="XX"))
        self.assertEqual(response.status_code, 422)

    def test_todas_as_ufs_e_posicoes_geram_previsao(self):
        ufs = ["AC", "AL", "AM", "AP", "BA", "CE", "DF", "ES", "GO", "MA", "MG", "MS", "MT", "PA",
               "PB", "PE", "PI", "PR", "RJ", "RN", "RO", "RR", "RS", "SC", "SE", "SP", "TO"]
        for uf in ufs:
            for posicao in POSICAO_OCUPACAO_MAP:
                with self.subTest(uf=uf, posicao=posicao):
                    response = self.client.post("/predict", json=self.payload(sigla_uf=uf, posicao_ocupacao=posicao))
                    self.assertEqual(response.status_code, 200, response.text)
                    self.assertTrue(math.isfinite(response.json()["renda_estimada"]))

    def test_consistencia_api_vs_inferencia_direta(self):
        bundle = ModelLoader.get_bundle()
        features = build_model_features(PredictInput(**self.payload()))
        residual = features[bundle.residual_model.feature_names_].copy()
        for col in residual.select_dtypes(include=["object", "category"]).columns:
            residual[col] = residual[col].astype(str).fillna("MISSING")
        log_pred = bundle.mincer_model.predict(features[MINCER_COLUMNS])[0] + bundle.residual_model.predict(residual)[0]
        esperado = round(math.exp(log_pred) * bundle.smearing_factor, 2)
        obtido = self.client.post("/predict", json=self.payload()).json()["renda_estimada"]
        self.assertAlmostEqual(obtido, esperado, places=2)


class FeatureSchemaTest(unittest.TestCase):
    def test_atributos_de_inferencia_cobrem_os_atributos_de_treino(self):
        bundle = ModelLoader.get_bundle()
        features = build_model_features(PredictInput(**SAMPLE_REQUEST))
        faltantes = set(bundle.residual_model.feature_names_) - set(features.columns)
        self.assertEqual(faltantes, set())
        self.assertTrue(set(MINCER_COLUMNS) <= set(features.columns))

    def test_ordem_e_quantidade_de_atributos_do_residual(self):
        bundle = ModelLoader.get_bundle()
        self.assertEqual(len(bundle.residual_model.feature_names_), 22)

    def test_codigos_semanticos_da_pnad(self):
        # PNAD anual: 0 indígena, 2 branca, 4 preta, 6 amarela, 8 parda
        self.assertEqual(RACA_COR_MAP["parda"], "8")
        self.assertEqual(RACA_COR_MAP["amarela"], "6")
        self.assertEqual(RACA_COR_MAP["indigena"], "0")
        # Base V3: 1 empregado, 2 conta própria, 3 empregador
        self.assertEqual(POSICAO_OCUPACAO_MAP["empregado"], "1")
        self.assertEqual(POSICAO_OCUPACAO_MAP["empregador"], "3")
        # Último curso frequentado: 4 fundamental, 5 médio, 6 superior
        self.assertEqual(GRAU_FREQUENTADO_MAP["medio_completo"], "5")
        self.assertEqual(GRAU_FREQUENTADO_MAP["superior_incompleto"], "6")

    def test_carteira_nula_para_nao_empregados(self):
        for posicao in ("conta_propria", "empregador"):
            data = dict(SAMPLE_REQUEST, posicao_ocupacao=posicao, possui_carteira_assinada=True)
            features = build_model_features(PredictInput(**data))
            self.assertIsNone(features.loc[0, "possui_carteira_assinada"])
            self.assertEqual(features.loc[0, "estudo_x_carteira"], 0.0)

    def test_tocantins_compatibilizado_com_goias(self):
        features = build_model_features(PredictInput(**dict(SAMPLE_REQUEST, sigla_uf="TO")))
        self.assertEqual(features.loc[0, "sigla_uf"], "GO")
        self.assertEqual(features.loc[0, "regiao"], "5")

    @unittest.skipUnless(TRAIN_PATH.exists(), "base V3 local indisponível")
    def test_codigos_produzidos_existem_na_base_de_treino(self):
        train = pd.read_parquet(TRAIN_PATH)
        for coluna, mapa in [("raca_cor", RACA_COR_MAP), ("ultimo_grau_frequentado", GRAU_FREQUENTADO_MAP)]:
            validos = set(train[coluna].dropna().astype(str))
            with self.subTest(coluna=coluna):
                self.assertTrue(set(mapa.values()) <= validos, f"{coluna}: {set(mapa.values()) - validos}")
        validos_posicao = set(train["posicao_ocupacao"].dropna().astype(str))
        for chave in ("empregado", "empregador", "conta_propria"):
            self.assertIn(POSICAO_OCUPACAO_MAP[chave], validos_posicao)


if __name__ == "__main__":
    unittest.main()

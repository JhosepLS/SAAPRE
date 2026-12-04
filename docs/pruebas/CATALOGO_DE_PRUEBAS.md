# Catálogo de pruebas

Generado automáticamente por `scripts/gen_catalogo_pruebas.py`; no se edita a mano.

- Backend (pytest): **125** funciones de prueba (algunas parametrizadas generan más casos).
- Frontend (Vitest): **24** casos descritos.

## Backend

| Archivo | Nivel | Prueba | Qué verifica | Requisitos |
|---------|-------|--------|--------------|------------|
| `test_api_flow.py` | Integración / sistema | `test_vincular_cuenta` | vincular cuenta | RF-01, RF-07, RF-10..14, RQ-06 |
| `test_api_flow.py` | Integración / sistema | `test_cuenta_inexistente_en_riot` | cuenta inexistente en riot | RF-01, RF-07, RF-10..14, RQ-06 |
| `test_api_flow.py` | Integración / sistema | `test_cs2_aun_no_esta_disponible` | cs2 aun no esta disponible | RF-01, RF-07, RF-10..14, RQ-06 |
| `test_api_flow.py` | Integración / sistema | `test_analisis_sin_partidas` | analisis sin partidas | RF-01, RF-07, RF-10..14, RQ-06 |
| `test_api_flow.py` | Integración / sistema | `test_sincronizar_guarda_partidas_y_tiene_enfriamiento` | sincronizar guarda partidas y tiene enfriamiento | RF-01, RF-07, RF-10..14, RQ-06 |
| `test_api_flow.py` | Integración / sistema | `test_sincronizar_jugador_inexistente` | sincronizar jugador inexistente | RF-01, RF-07, RF-10..14, RQ-06 |
| `test_api_flow.py` | Integración / sistema | `test_analisis_evolucion_y_parches` | analisis evolucion y parches | RF-01, RF-07, RF-10..14, RQ-06 |
| `test_api_flow.py` | Integración / sistema | `test_analisis_exige_el_juego_correcto` | analisis exige el juego correcto | RF-01, RF-07, RF-10..14, RQ-06 |
| `test_api_flow.py` | Integración / sistema | `test_recomendaciones` | recomendaciones | RF-01, RF-07, RF-10..14, RQ-06 |
| `test_api_flow.py` | Integración / sistema | `test_estado_del_modelo_sin_entrenar` | estado del modelo sin entrenar | RF-01, RF-07, RF-10..14, RQ-06 |
| `test_api_flow.py` | Integración / sistema | `test_ciclo_completo_de_entrenamiento` | ciclo completo de entrenamiento | RF-01, RF-07, RF-10..14, RQ-06 |
| `test_api_flow.py` | Integración / sistema | `test_recolectar_como_administrador` | recolectar como administrador | RF-01, RF-07, RF-10..14, RQ-06 |
| `test_api_flow.py` | Integración / sistema | `test_reentrenar_sin_datos_suficientes` | reentrenar sin datos suficientes | RF-01, RF-07, RF-10..14, RQ-06 |
| `test_api_flow.py` | Integración / sistema | `test_tiempos_de_respuesta_cumplen_rq06` | RQ-06: consultas de análisis en ≤ 2 s (con datos de una cuenta y modelo activo). | RF-01, RF-07, RF-10..14, RQ-06 |
| `test_api_flow.py` | Integración / sistema | `test_clave_de_riot_vencida_no_se_filtra` | clave de riot vencida no se filtra | RF-01, RF-07, RF-10..14, RQ-06 |
| `test_api_flow.py` | Integración / sistema | `test_sin_clave_de_riot_configurada` | sin clave de riot configurada | RF-01, RF-07, RF-10..14, RQ-06 |
| `test_api_flow.py` | Integración / sistema | `test_riot_limita_las_peticiones` | riot limita las peticiones | RF-01, RF-07, RF-10..14, RQ-06 |
| `test_api_flow.py` | Integración / sistema | `test_riot_caido` | riot caido | RF-01, RF-07, RF-10..14, RQ-06 |
| `test_api_flow.py` | Integración / sistema | `test_sin_base_de_datos_configurada` | sin base de datos configurada | RF-01, RF-07, RF-10..14, RQ-06 |
| `test_api_flow.py` | Integración / sistema | `test_actualizaciones_simultaneas_devuelven_409` | actualizaciones simultaneas devuelven 409 | RF-01, RF-07, RF-10..14, RQ-06 |
| `test_api_security.py` | Seguridad | `test_health_publico` | health publico | RNF-09 |
| `test_api_security.py` | Seguridad | `test_cabeceras_de_seguridad` | cabeceras de seguridad | RNF-09 |
| `test_api_security.py` | Seguridad | `test_endpoints_admin_exigen_autenticacion` | endpoints admin exigen autenticacion | RNF-09 |
| `test_api_security.py` | Seguridad | `test_admin_sin_clave_configurada_rechaza_todo` | admin sin clave configurada rechaza todo | RNF-09 |
| `test_api_security.py` | Seguridad | `test_rechaza_campos_adicionales` | rechaza campos adicionales | RNF-09 |
| `test_api_security.py` | Seguridad | `test_valida_entradas` | valida entradas | RNF-09 |
| `test_api_security.py` | Seguridad | `test_entrada_valida_llega_a_la_logica` | entrada valida llega a la logica | RNF-09 |
| `test_api_security.py` | Seguridad | `test_limite_de_peticiones` | limite de peticiones | RNF-09 |
| `test_api_security.py` | Seguridad | `test_cors_solo_origenes_permitidos` | cors solo origenes permitidos | RNF-09 |
| `test_api_security.py` | Seguridad | `test_docs_desactivadas_en_produccion` | docs desactivadas en produccion | RNF-09 |
| `test_api_security.py` | Seguridad | `test_inyeccion_sql_en_riot_id_no_rompe_nada` | inyeccion sql en riot id no rompe nada | RNF-09 |
| `test_api_security.py` | Seguridad | `test_limites_de_los_parametros_administrativos` | limites de los parametros administrativos | RNF-09 |
| `test_api_security.py` | Seguridad | `test_los_errores_no_revelan_la_clave_de_riot` | los errores no revelan la clave de riot | RNF-09 |
| `test_api_security.py` | Seguridad | `test_enumerar_jugadores_solo_expone_datos_publicos` | enumerar jugadores solo expone datos publicos | RNF-09 |
| `test_config.py` | Unitaria | `test_secretos_no_aparecen_en_repr` | secretos no aparecen en repr | RNF-06, RNF-09 |
| `test_config.py` | Unitaria | `test_produccion_exige_secretos` | produccion exige secretos | RNF-06, RNF-09 |
| `test_config.py` | Unitaria | `test_produccion_exige_ssl_en_base_de_datos` | produccion exige ssl en base de datos | RNF-06, RNF-09 |
| `test_config.py` | Unitaria | `test_cors_rechaza_comodin` | cors rechaza comodin | RNF-06, RNF-09 |
| `test_config.py` | Unitaria | `test_carga_el_archivo_env_con_cors_separado_por_comas` | Regresión: .env.example escribe los orígenes separados por coma, no como JSON. | RNF-06, RNF-09 |
| `test_config.py` | Unitaria | `test_env_example_se_puede_cargar` | env example se puede cargar | RNF-06, RNF-09 |
| `test_migrations.py` | Integración | `test_migracion_crea_las_siete_tablas` | migracion crea las siete tablas | RNF-03 (esquema de la Fig. 14) |
| `test_migrations.py` | Integración | `test_esquema_migrado_coincide_con_los_modelos` | esquema migrado coincide con los modelos | RNF-03 (esquema de la Fig. 14) |
| `test_migrations.py` | Integración | `test_migracion_es_reversible` | migracion es reversible | RNF-03 (esquema de la Fig. 14) |
| `test_ml.py` | Unitaria | `test_modelos_entrenan_y_cumplen_umbrales` | modelos entrenan y cumplen umbrales | RF-04, RF-05, RQ-01..03, RQ-04, RQ-05, RQ-07, RNF-03, RNF-08 |
| `test_ml.py` | Unitaria | `test_entrenamiento_reproducible` | entrenamiento reproducible | RF-04, RF-05, RQ-01..03, RQ-04, RQ-05, RQ-07, RNF-03, RNF-08 |
| `test_ml.py` | Unitaria | `test_kda_del_escenario_ilustrativo` | kda del escenario ilustrativo | RF-04, RF-05, RQ-01..03, RQ-04, RQ-05, RQ-07, RNF-03, RNF-08 |
| `test_ml.py` | Unitaria | `test_detectores_reportan_drift_ante_cambio` | detectores reportan drift ante cambio | RF-04, RF-05, RQ-01..03, RQ-04, RQ-05, RQ-07, RNF-03, RNF-08 |
| `test_ml.py` | Unitaria | `test_monitor_registra_resultados` | monitor registra resultados | RF-04, RF-05, RQ-01..03, RQ-04, RQ-05, RQ-07, RNF-03, RNF-08 |
| `test_ml.py` | Unitaria | `test_metricas_de_calidad_rq` | metricas de calidad rq | RF-04, RF-05, RQ-01..03, RQ-04, RQ-05, RQ-07, RNF-03, RNF-08 |
| `test_ml.py` | Unitaria | `test_artefacto_con_integridad` | artefacto con integridad | RF-04, RF-05, RQ-01..03, RQ-04, RQ-05, RQ-07, RNF-03, RNF-08 |
| `test_ml.py` | Unitaria | `test_artefacto_no_sale_del_directorio` | artefacto no sale del directorio | RF-04, RF-05, RQ-01..03, RQ-04, RQ-05, RQ-07, RNF-03, RNF-08 |
| `test_models_db.py` | Unitaria | `test_esquema_tiene_las_siete_tablas_del_er` | esquema tiene las siete tablas del er | RNF-03, RNF-07, RNF-09 |
| `test_models_db.py` | Unitaria | `test_resultado_pertenece_al_jugador` | resultado pertenece al jugador | RNF-03, RNF-07, RNF-09 |
| `test_models_db.py` | Unitaria | `test_repositorio_consulta_parametrizada` | repositorio consulta parametrizada | RNF-03, RNF-07, RNF-09 |
| `test_models_db.py` | Unitaria | `test_modelo_activo_por_juego` | modelo activo por juego | RNF-03, RNF-07, RNF-09 |
| `test_pipeline.py` | Unitaria | `test_token_bucket_respeta_la_tasa` | token bucket respeta la tasa | RNF-02 |
| `test_pipeline.py` | Unitaria | `test_colector_exige_clave` | colector exige clave | RNF-02 |
| `test_pipeline.py` | Unitaria | `test_colector_reintenta_ante_429` | colector reintenta ante 429 | RNF-02 |
| `test_preprocessor.py` | Unitaria | `test_kda` | kda | RF-03 |
| `test_preprocessor.py` | Unitaria | `test_puntaje_acotado_entre_0_y_1` | puntaje acotado entre 0 y 1 | RF-03 |
| `test_preprocessor.py` | Unitaria | `test_limpieza_descarta_registros_no_comparables` | limpieza descarta registros no comparables | RF-03 |
| `test_preprocessor.py` | Unitaria | `test_limpieza_ordena_cronologicamente_y_acepta_vacio` | limpieza ordena cronologicamente y acepta vacio | RF-03 |
| `test_preprocessor.py` | Unitaria | `test_limpieza_exige_columnas` | limpieza exige columnas | RF-03 |
| `test_preprocessor.py` | Unitaria | `test_normalizacion_calcula_metricas_por_minuto` | normalizacion calcula metricas por minuto | RF-03 |
| `test_preprocessor.py` | Unitaria | `test_participacion_con_cero_muertes_del_equipo` | participacion con cero muertes del equipo | RF-03 |
| `test_preprocessor.py` | Unitaria | `test_variables_usan_solo_partidas_anteriores` | variables usan solo partidas anteriores | RF-03 |
| `test_preprocessor.py` | Unitaria | `test_no_hay_fuga_de_la_partida_objetivo` | no hay fuga de la partida objetivo | RF-03 |
| `test_preprocessor.py` | Unitaria | `test_historial_separado_por_jugador` | historial separado por jugador | RF-03 |
| `test_preprocessor.py` | Unitaria | `test_variables_para_la_proxima_partida` | variables para la proxima partida | RF-03 |
| `test_rate_limiter.py` | Unitaria | `test_ventana_corta_20_por_segundo` | ventana corta 20 por segundo | RNF-02 |
| `test_rate_limiter.py` | Unitaria | `test_ventana_larga_100_en_2_minutos` | ventana larga 100 en 2 minutos | RNF-02 |
| `test_rate_limiter.py` | Unitaria | `test_nunca_mas_de_20_en_un_segundo` | nunca mas de 20 en un segundo | RNF-02 |
| `test_rate_limiter.py` | Unitaria | `test_limites_invalidos` | limites invalidos | RNF-02 |
| `test_rate_limiter.py` | Unitaria | `test_cada_region_tiene_su_propio_contador` | cada region tiene su propio contador | RNF-02 |
| `test_rate_limiter.py` | Unitaria | `test_seguro_entre_hilos` | seguro entre hilos | RNF-02 |
| `test_rate_limiter.py` | Unitaria | `test_configuracion_aplica_margen` | configuracion aplica margen | RNF-02 |
| `test_recommendation.py` | Unitaria | `test_pocas_partidas_pide_mas_datos` | pocas partidas pide mas datos | RF-12 |
| `test_recommendation.py` | Unitaria | `test_desempeno_estable_mantiene` | desempeno estable mantiene | RF-12 |
| `test_recommendation.py` | Unitaria | `test_detecta_muertes_y_kda_bajos` | detecta muertes y kda bajos | RF-12 |
| `test_recommendation.py` | Unitaria | `test_detecta_caida_tras_el_parche` | detecta caida tras el parche | RF-12 |
| `test_recommendation.py` | Unitaria | `test_no_compara_con_parche_con_pocas_partidas` | no compara con parche con pocas partidas | RF-12 |
| `test_recommendation.py` | Unitaria | `test_winrate_bajo_y_probabilidad_baja` | winrate bajo y probabilidad baja | RF-12 |
| `test_recommendation.py` | Unitaria | `test_son_objetos_de_valor_no_persistidos` | son objetos de valor no persistidos | RF-12 |
| `test_recommendation.py` | Unitaria | `test_agregacion_por_parche` | agregacion por parche | RF-12 |
| `test_repository.py` | Unitaria | `test_guarda_partidas_y_metricas` | guarda partidas y metricas | RF-01, RNF-09 |
| `test_repository.py` | Unitaria | `test_es_idempotente` | es idempotente | RF-01, RNF-09 |
| `test_repository.py` | Unitaria | `test_dos_jugadores_comparten_la_misma_partida` | dos jugadores comparten la misma partida | RF-01, RNF-09 |
| `test_repository.py` | Unitaria | `test_parche_toma_la_fecha_mas_antigua` | parche toma la fecha mas antigua | RF-01, RNF-09 |
| `test_repository.py` | Unitaria | `test_parches_se_ordenan_numericamente` | parches se ordenan numericamente | RF-01, RNF-09 |
| `test_repository.py` | Unitaria | `test_consultas_por_jugador_y_juego` | consultas por jugador y juego | RF-01, RNF-09 |
| `test_retraining_drift.py` | Integración | `test_entrena_versiona_y_activa` | entrena versiona y activa | RF-04, RF-05, RF-06, RF-09, RF-11, RNF-03, RNF-08, RQ-04, RQ-05, RQ-07 |
| `test_retraining_drift.py` | Integración | `test_reproducible_con_la_misma_semilla` | reproducible con la misma semilla | RF-04, RF-05, RF-06, RF-09, RF-11, RNF-03, RNF-08, RQ-04, RQ-05, RQ-07 |
| `test_retraining_drift.py` | Integración | `test_solo_una_version_activa_por_juego` | solo una version activa por juego | RF-04, RF-05, RF-06, RF-09, RF-11, RNF-03, RNF-08, RQ-04, RQ-05, RQ-07 |
| `test_retraining_drift.py` | Integración | `test_rechaza_parche_inexistente_y_pocos_datos` | rechaza parche inexistente y pocos datos | RF-04, RF-05, RF-06, RF-09, RF-11, RNF-03, RNF-08, RQ-04, RQ-05, RQ-07 |
| `test_retraining_drift.py` | Integración | `test_rechaza_datos_con_un_solo_resultado` | rechaza datos con un solo resultado | RF-04, RF-05, RF-06, RF-09, RF-11, RNF-03, RNF-08, RQ-04, RQ-05, RQ-07 |
| `test_retraining_drift.py` | Integración | `test_amplia_la_ventana_si_el_parche_tiene_pocos_datos` | amplia la ventana si el parche tiene pocos datos | RF-04, RF-05, RF-06, RF-09, RF-11, RNF-03, RNF-08, RQ-04, RQ-05, RQ-07 |
| `test_retraining_drift.py` | Integración | `test_prediccion_con_modelo_activo` | prediccion con modelo activo | RF-04, RF-05, RF-06, RF-09, RF-11, RNF-03, RNF-08, RQ-04, RQ-05, RQ-07 |
| `test_retraining_drift.py` | Integración | `test_prediccion_requiere_historial_minimo` | prediccion requiere historial minimo | RF-04, RF-05, RF-06, RF-09, RF-11, RNF-03, RNF-08, RQ-04, RQ-05, RQ-07 |
| `test_retraining_drift.py` | Integración | `test_artefacto_manipulado_no_se_carga` | artefacto manipulado no se carga | RF-04, RF-05, RF-06, RF-09, RF-11, RNF-03, RNF-08, RQ-04, RQ-05, RQ-07 |
| `test_retraining_drift.py` | Integración | `test_detecta_drift_tras_cambio_de_parche_y_se_recupera` | detecta drift tras cambio de parche y se recupera | RF-04, RF-05, RF-06, RF-09, RF-11, RNF-03, RNF-08, RQ-04, RQ-05, RQ-07 |
| `test_retraining_drift.py` | Integración | `test_sin_cambio_de_comportamiento_adwin_no_da_falsa_alarma` | RQ-07: con la misma relación en ambos parches, ADWIN no debe alertar. | RF-04, RF-05, RF-06, RF-09, RF-11, RNF-03, RNF-08, RQ-04, RQ-05, RQ-07 |
| `test_retraining_drift.py` | Integración | `test_sin_modelo_o_con_pocos_datos_no_evalua` | sin modelo o con pocos datos no evalua | RF-04, RF-05, RF-06, RF-09, RF-11, RNF-03, RNF-08, RQ-04, RQ-05, RQ-07 |
| `test_retraining_drift.py` | Integración | `test_umbrales_de_calidad_se_informan` | umbrales de calidad se informan | RF-04, RF-05, RF-06, RF-09, RF-11, RNF-03, RNF-08, RQ-04, RQ-05, RQ-07 |
| `test_riot_collector.py` | Unitaria | `test_parche_desde_game_version` | parche desde game version | RF-01, RF-10, RNF-02, RNF-06 |
| `test_riot_collector.py` | Unitaria | `test_normaliza_una_partida` | normaliza una partida | RF-01, RF-10, RNF-02, RNF-06 |
| `test_riot_collector.py` | Unitaria | `test_duracion_en_milisegundos_en_partidas_antiguas` | duracion en milisegundos en partidas antiguas | RF-01, RF-10, RNF-02, RNF-06 |
| `test_riot_collector.py` | Unitaria | `test_partida_sin_el_jugador_se_descarta` | partida sin el jugador se descarta | RF-01, RF-10, RNF-02, RNF-06 |
| `test_riot_collector.py` | Unitaria | `test_no_se_guardan_datos_de_otros_jugadores` | no se guardan datos de otros jugadores | RF-01, RF-10, RNF-02, RNF-06 |
| `test_riot_collector.py` | Unitaria | `test_cuenta_por_riot_id_envia_la_clave_en_cabecera` | cuenta por riot id envia la clave en cabecera | RF-01, RF-10, RNF-02, RNF-06 |
| `test_riot_collector.py` | Unitaria | `test_riot_id_con_espacios_y_simbolos_se_codifica` | riot id con espacios y simbolos se codifica | RF-01, RF-10, RNF-02, RNF-06 |
| `test_riot_collector.py` | Unitaria | `test_cuenta_inexistente` | cuenta inexistente | RF-01, RF-10, RNF-02, RNF-06 |
| `test_riot_collector.py` | Unitaria | `test_clave_invalida_o_vencida` | clave invalida o vencida | RF-01, RF-10, RNF-02, RNF-06 |
| `test_riot_collector.py` | Unitaria | `test_sin_clave_configurada` | sin clave configurada | RF-01, RF-10, RNF-02, RNF-06 |
| `test_riot_collector.py` | Unitaria | `test_lista_ids_y_limita_el_conteo` | lista ids y limita el conteo | RF-01, RF-10, RNF-02, RNF-06 |
| `test_riot_collector.py` | Unitaria | `test_valida_identificadores_antes_de_pedir` | valida identificadores antes de pedir | RF-01, RF-10, RNF-02, RNF-06 |
| `test_riot_collector.py` | Unitaria | `test_fetch_matches_devuelve_partidas_normalizadas` | fetch matches devuelve partidas normalizadas | RF-01, RF-10, RNF-02, RNF-06 |
| `test_riot_collector.py` | Unitaria | `test_partida_ausente_se_omite_pero_el_resto_continua` | partida ausente se omite pero el resto continua | RF-01, RF-10, RNF-02, RNF-06 |
| `test_riot_collector.py` | Unitaria | `test_reintenta_ante_429_y_500` | reintenta ante 429 y 500 | RF-01, RF-10, RNF-02, RNF-06 |
| `test_riot_collector.py` | Unitaria | `test_respeta_retry_after` | respeta retry after | RF-01, RF-10, RNF-02, RNF-06 |
| `test_riot_collector.py` | Unitaria | `test_agota_reintentos_por_limite_de_tasa` | agota reintentos por limite de tasa | RF-01, RF-10, RNF-02, RNF-06 |
| `test_riot_collector.py` | Unitaria | `test_error_5xx_persistente` | error 5xx persistente | RF-01, RF-10, RNF-02, RNF-06 |
| `test_riot_collector.py` | Unitaria | `test_error_de_red_se_reintenta` | error de red se reintenta | RF-01, RF-10, RNF-02, RNF-06 |
| `test_riot_collector.py` | Unitaria | `test_cada_peticion_pasa_por_el_limitador` | cada peticion pasa por el limitador | RF-01, RF-10, RNF-02, RNF-06 |
| `test_riot_collector.py` | Unitaria | `test_la_clave_no_aparece_en_los_logs` | la clave no aparece en los logs | RF-01, RF-10, RNF-02, RNF-06 |
| `test_riot_collector.py` | Unitaria | `test_enrutamiento_invalido` | enrutamiento invalido | RF-01, RF-10, RNF-02, RNF-06 |

## Frontend

| Archivo | Caso | Requisitos |
|---------|------|------------|
| `AccountLinkForm.test.tsx` | acepta %s | RF-10 |
| `AccountLinkForm.test.tsx` | rechaza %s | RF-10 |
| `AccountLinkForm.test.tsx` | no llama a la API si el Riot ID es inválido | RF-10 |
| `AccountLinkForm.test.tsx` | vincula y avisa al padre | RF-10 |
| `AccountLinkForm.test.tsx` | muestra el error de la API | RF-10 |
| `AccountLinkForm.test.tsx` | CS2 aparece deshabilitado hasta tener FACEIT | RF-10 |
| `AnalysisPage.test.tsx` | vincula la cuenta y muestra resumen, gráficos y recomendaciones | RF-08, RF-10, RF-12, RF-13 |
| `AnalysisPage.test.tsx` | cambiar el rango de parches vuelve a consultar la evolución | RF-08, RF-10, RF-12, RF-13 |
| `AnalysisPage.test.tsx` | sin modelo entrenado muestra un guion en la predicción | RF-08, RF-10, RF-12, RF-13 |
| `AnalysisPage.test.tsx` | actualizar partidas informa el resultado y recarga | RF-08, RF-10, RF-12, RF-13 |
| `AnalysisPage.test.tsx` | muestra el enfriamiento (429) sin romper la página | RF-08, RF-10, RF-12, RF-13 |
| `AnalysisPage.test.tsx` | jugador sin partidas muestra el mensaje de la API | RF-08, RF-10, RF-12, RF-13 |
| `apiClient.test.ts` | envía el Riot ID como JSON y devuelve el jugador | RF-07, RNF-09 |
| `apiClient.test.ts` | muestra el detalle que envía la API | RF-07, RNF-09 |
| `apiClient.test.ts` | usa un mensaje genérico en errores de validación (422) | RF-07, RNF-09 |
| `apiClient.test.ts` | no muestra cuerpos que no son JSON | RF-07, RNF-09 |
| `apiClient.test.ts` | informa cuando no hay conexión | RF-07, RNF-09 |
| `apiClient.test.ts` | arma las rutas de consulta | RF-07, RNF-09 |
| `ModelStatusPage.test.tsx` | muestra el modelo activo y el estado de drift | RF-14 |
| `ModelStatusPage.test.tsx` | resalta el drift detectado y los detectores | RF-14 |
| `ModelStatusPage.test.tsx` | explica cuando todavía no hay modelo | RF-14 |
| `PerformanceCharts.test.tsx` | dibuja una gráfica por métrica con los parches en el eje | RF-08 |
| `PerformanceCharts.test.tsx` | funciona con un solo parche (un punto) | RF-08 |
| `PerformanceCharts.test.tsx` | explica cuando no hay datos | RF-08 |

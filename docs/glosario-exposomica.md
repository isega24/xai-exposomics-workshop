# Glosario de exposómica para el ponente

Vocabulario del dominio que aparece en el deck y que la audiencia (epidemiólogos de ISGlobal)
da por sabido. Sirve para preparar la charla y para responder preguntas; no va en las
diapositivas.

## Términos generales

**Exposure (exposición).** Todo lo que le llega a una persona desde fuera de su genoma y puede
influir en su salud:

- química: PFAS, metales, pesticidas, ftalatos, BPA;
- física: NO₂, PM2.5, ruido, temperatura, espacios verdes;
- estilo de vida: dieta (fibra), actividad física, tabaco, sueño;
- social: nivel socioeconómico, barrio.

En machine learning, una exposure es una variable de entrada (feature). Que esté en el modelo
no significa que cause nada: eso es otra pregunta (diapo "An explanation describes the model").

**Exposoma.** La suma de todas las exposiciones de una persona a lo largo de su vida, desde la
concepción. Es el complemento del genoma: el genoma es lo que traes, el exposoma es todo lo
que te pasa.

**Outcome.** El efecto de salud que se estudia (HOMA-IR, diabetes, asma). El par habitual es
exposure (causa candidata) y outcome (efecto). En el bloque de métricas del deck se dice
"condition" cuando se habla de casos.

## PFAS, PFOA y PFOS

**PFAS** (sustancias perfluoroalquiladas y polifluoroalquiladas) son los *forever chemicals*.
Tienen cadenas de carbono rodeadas de flúor; el enlace carbono-flúor es de los más fuertes de
la química. Por eso repelen agua y grasa, y por eso casi no se degradan. En el ejemplo de
participante X, "PFAS" es el nombre de la familia.

| | PFOA | PFOS |
| --- | --- | --- |
| Nombre | ácido perfluorooctanoico | sulfonato de perfluorooctano |
| Uso conocido | fabricación del teflón (sartenes antiadherentes) | Scotchgard (impermeabilizante textil), espumas contra incendios |
| Vida media en el cuerpo | unos 3 años | unos 5 años |
| IARC (2023) | grupo 1, carcinógeno | grupo 2B, posible carcinógeno |
| Convenio de Estocolmo | restringido desde 2019 | restringido desde 2009 |

**Por qué importan:**

- Están en la sangre de casi toda la población. Llegan por el agua potable, los alimentos, el
  polvo doméstico y los envases.
- Se asocian con colesterol más alto, peor respuesta a las vacunas en niños, alteraciones de
  tiroides y menor peso al nacer.

**Por qué salen en el deck.** Se miden juntos en sangre y están muy correlacionados, porque
comparten fuentes y los dos se acumulan. Son el ejemplo de manual de la diapo "Correlated
exposures blur the credit": cuando dos exposiciones llevan la misma información, el modelo
reparte el mérito entre ellas casi al azar.

**Aviso para decirlo en voz alta.** En el deck, la relación entre PFOA, PFOS y el outcome es
simulada. El reparto 50:50 lo fijamos nosotros para poder comparar con la verdad; no es un
hallazgo.

Las cifras de vida media, de la IARC y del convenio son de conocimiento general. Conviene
confirmarlas en la fuente original antes de citarlas en público.

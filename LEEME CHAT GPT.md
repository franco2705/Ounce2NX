# LEEME CHAT GPT

## Objetivo principal: optimizar el rendimiento en Nintendo Switch

Continúa desarrollando y optimizando Ounce2NX con prioridad en conseguir mejoras **reales, medibles y reproducibles de rendimiento en la Nintendo Switch**. No te limites a refactors, validaciones o cambios cosméticos.

### Prioridades técnicas

1. **CPU:** identifica trabajo innecesario, cuellos de botella, copias redundantes, asignaciones frecuentes y operaciones costosas. Optimiza los caminos críticos sin romper la compatibilidad.
2. **GPU / NVN:** revisa el uso de GPU, sincronización, comandos, transferencias, tamaños y formatos. Reduce trabajo redundante y overhead cuando sea seguro.
3. **RAM:** reduce el uso máximo y las asignaciones temporales; evita copias grandes y fragmentación innecesaria. Ten en cuenta los límites reales de memoria de Switch y los distintos perfiles de Bananza.
4. **Carga y almacenamiento:** optimiza lectura de archivos, RomFS, NSO, shaders, cachés y tiempos de inicio/carga. Evita recalcular o volver a leer datos que puedan reutilizarse de forma segura.
5. **Shaders y cachés:** reduce compilaciones repetidas, esperas y trabajo duplicado; comprueba que las claves de caché incluyan todos los datos necesarios para evitar resultados incorrectos.
6. **Donkey Kong Bananza:** investiga especialmente los cuellos de botella y regresiones que afecten a Bananza, sin perjudicar otros juegos ni las funciones existentes.
7. **Windows:** conserva y mantén el soporte nativo de Windows. Las optimizaciones compartidas no deben introducir regresiones en Windows ni en Linux.

### Método obligatorio de trabajo

- Inspecciona el código y localiza primero los cuellos de botella reales antes de cambiarlo.
- Prioriza cambios pequeños, concretos y técnicamente justificados.
- Cuando sea posible, crea benchmarks antes/después para CPU, RAM, tiempos de carga, procesamiento de shaders y otras rutas relevantes. Usa las mismas condiciones y datos de prueba.
- Distingue claramente entre mejoras de rendimiento, correcciones de bugs, endurecimiento de seguridad y cambios de mantenimiento.
- No afirmes que aumentó el FPS si no existe una medición que lo demuestre. Si no puedes probar en hardware Switch, indícalo y usa pruebas de host solo como evidencia limitada.
- Añade pruebas de regresión para cada optimización importante. Ejecuta los tests y builds disponibles en CI.
- Comprueba overflow, límites, concurrencia, memoria y compatibilidad. No sacrifiques estabilidad, precisión, seguridad ni compatibilidad por una mejora teórica.
- No elimines funciones ni reduzcas compatibilidad para conseguir resultados artificiales.
- No hagas commits vacíos, cambios cosméticos presentados como optimizaciones ni benchmarks engañosos.
- Mantén los cambios organizados en la rama correspondiente y deja un resumen claro de qué se optimizó, qué pruebas pasaron y qué queda pendiente.

### Criterio de éxito

El objetivo es que Ounce2NX funcione mejor en la **Nintendo Switch real**: menos overhead de CPU/GPU, menor presión de RAM y/o tiempos de carga más bajos, según lo que se pueda demostrar. Cada mejora debe tener una explicación técnica y, cuando sea viable, resultados comparables antes y después.

**Continúa trabajando de forma autónoma sobre estas prioridades, sin detenerte en tareas menores mientras queden oportunidades de rendimiento relevantes y verificables.**

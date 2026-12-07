# Spec 002 — Modelado y scripts

Estado: **en construcción** para el cargador de scripts y el caso guía. El resto de herramientas de este archivo sigue siendo el objetivo, no está implementado.

## Referencia

El criterio de modelado sigue el de un servidor MCP de Revit con scripts por nombre. Se toma el criterio, no el catálogo de herramientas:

- Un elemento por llamada no escala y deja geometría a medias.
- Lo repetido o acoplado va en un script.
- El script entra por nombre, desde una carpeta versionada. No se acepta código fuente en la llamada.
- `dry_run` comprueba que el script define `run` y no toca el modelo.
- Si el script falla, no queda un modelo a medias.

En Revit eso se envuelve en un `TransactionGroup`. Robot no tiene ese grupo. El equivalente es una sola operación COM: si el script ya llamó a `Project.New` y luego falla, se cierra el proyecto sin guardar.

No se portan láminas, familias, armadura ni avisos. Eso pertenece a un servidor de Revit.

## Coordenadas

Las herramientas de este corte reciben milímetros y convierten dentro de Robot: `robot_create_bar` y `robot_get_structure` usan milímetros. La unidad se lee con `Preferences.Units.GetName(I_UT_STRUCTURE_DIMENSION)`. Si el nombre no es m, mm, cm, ft o in, la alta se rechaza y no se adivina el coeficiente.

`robot_get_units` devuelve también `GetCoeff`, sin usarlo todavía para convertir. El script `guide_beam` sigue con los números de la guía, porque crea un proyecto nuevo y escribe en la unidad de ese proyecto.

## Bucle de modelado

El bucle es: listar tipos, crear una barra entre dos puntos, leer la geometría creada. En Robot, con el programa ya abierto:

1. `robot_get_units`
2. `robot_create_bar` entre dos puntos en milímetros, dentro de `BeginMultiOperation` / `EndMultiOperation`
3. `robot_get_structure` para comprobar nudos, barras y longitud en milímetros

Estas tres no arrancan Robot. Un pórtico completo sigue siendo un script.

## Scripts

Carpeta `scripts/` de este repositorio. Cada archivo define `run(model, params)`.

- `robot_list_scripts` devuelve nombre, tamaño y la primera línea del docstring.
- `robot_run_script` ejecuta uno. `allow_new_project` tiene que ser verdadero si el script crea proyecto. `dry_run` no abre Robot.

## Modelado que falta para igualar la vía estructural

Sobre la misma `RobotModel` que usan los scripts, y solo después de fijar el coeficiente de unidades:

- nudos y barras en milímetros
- apoyos y secciones
- casos de carga y peso propio
- cálculo y lectura de esfuerzos de barra
- lectura del modelo creado, con los números de objeto de Robot

Esas operaciones sirven para una pieza. Un pórtico, una nave o una celosía se escribe como script.

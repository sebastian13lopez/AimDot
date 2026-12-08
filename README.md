# AimDot

Overlay de mirilla personalizable para Windows, pensado para juegos como Fortnite.

> [!IMPORTANT]
> **Pon el juego en modo "Pantalla completa en ventana".** En "Pantalla completa"
> (exclusiva) la mirilla no se ve. Es una limitación esperada de cualquier ventana
> externa, y AimDot no usa hooks para saltársela.

## Seguridad (anti-cheat)

AimDot es **solo una ventana externa transparente**. No inyecta DLL, no lee ni
escribe memoria de otros procesos, no engancha DirectX/Vulkan y no interactúa con
el proceso del juego. Aun así, no hay garantía de que un anti-cheat o un torneo
permita overlays de mirilla: revisa las reglas del juego antes de usarlo.

## Descargar y usar

1. Descarga `AimDot.exe` desde la página de *Releases* del repositorio.
2. Guárdalo en una carpeta fija (por ejemplo `Documentos\AimDot`). Si activas
   *Iniciar con Windows*, Windows lo buscará en esa ruta; si lo mueves, ábrelo una
   vez desde la nueva carpeta y la ruta se actualiza sola.
3. Ábrelo. No necesita instalación ni permisos de administrador.

El ejecutable no está firmado digitalmente, así que la primera vez Windows
SmartScreen puede mostrar *"Windows protegió tu PC"*: pulsa **Más información →
Ejecutar de todas formas**.

## Interfaz

- **Cabecera:** logo, interruptor *Mirilla visible* y el atajo para ocultarla.
- **Aviso:** recuerda usar el juego en «Pantalla completa en ventana».
- **Panel izquierdo:** perfiles con miniatura de su mirilla.
- **Centro:** vista previa en vivo con zoom 1×/2×/4×. A 1× la mirilla tiene su
  tamaño real. Fondos: cielo de día, atardecer, noche, nieve, desierto, bosque,
  interior oscuro y gris neutro, o **Mi captura**: una captura de tu propio juego
  (PNG, JPG, BMP o WebP) que se muestra a escala 1:1 y queda guardada.
- **Panel derecho:** pestañas *Mirilla*, *Posición* y *Ajustes*, en secciones
  plegables; cada una tiene su botón **Restablecer** y cada control una ayuda
  breve al pasar el ratón. Solo se muestran los controles que afectan al estilo
  elegido.
- **Ocultar mirilla mientras configuro** (activado de fábrica): mientras la
  ventana de AimDot está delante, la mirilla real se aparta para no verla
  duplicada con la vista previa, y vuelve en cuanto pasas al juego.
- La ventana se adapta a pantallas pequeñas y al escalado de Windows (125 %, 150 %…).

Al cerrar la ventana, AimDot sigue en la **bandeja del sistema**. Su menú permite
abrir la configuración, mostrar u ocultar la mirilla, elegir perfil o pasar al
siguiente/anterior y salir. Solo puede haber una copia abierta: abrirla de nuevo
muestra la ventana existente.

## Personalización

- **Estilos** (se eligen en una cuadrícula de miniaturas): cruz clásica, cruz +
  punto, punto, círculo, círculo con punto, cruz con círculo, en T, X diagonal,
  cruz asimétrica (largo horizontal y vertical distintos), chevron (^),
  triángulo, cuadrado, círculo segmentado e imagen PNG propia (máx. 1024×1024 px
  y 5 MB).
- **Ajustes:** color, opacidad, rotación, largo, largo vertical, grosor,
  separación, punto, radio o tamaño, número de tramos, contorno, brazos por
  separado, monitor y desplazamiento X/Y.
- Las medidas son píxeles físicos: no cambian con el escalado de Windows.

## Perfiles

- Panel izquierdo: crear, duplicar, renombrar (doble clic) y eliminar perfiles.
  El perfil seleccionado es el que se ve en pantalla.
- Incluye 15 presets de fábrica: *Clásica verde*, *Punto rojo*, *Cruz cian*,
  *Escopeta*, *T magenta*, *Precisión blanca*, *Micro punto*, *X naranja*,
  *Chevron amarillo*, *Triángulo lima*, *Cuadrado azul*, *Anillo con punto*,
  *Anillo segmentado*, *Francotirador* y *Círculo violeta*. Si actualizas desde
  una versión anterior, los nuevos se añaden solos al final de tu lista; los
  que borres se recuperan en *Ajustes → Presets de fábrica*.
- **Compartir:** *Copiar código* genera un texto `AIMDOT-…` (unos 60–120
  caracteres) que funciona sin servidor; *Exportar* crea un archivo `.json`.
- **Importar:** pega un código o abre un `.json`. Los valores fuera de rango se
  corrigen solos.
- Las imágenes PNG propias no se comparten: quien importe el perfil elige la suya.

## Atajos globales

Funcionan aunque el juego tenga el foco:

| Acción | Por defecto |
|---|---|
| Mostrar/ocultar mirilla | `Ctrl+Alt+H` |
| Perfil siguiente | `Ctrl+Alt+→` |
| Perfil anterior | `Ctrl+Alt+←` |

Se cambian en *Ajustes → Atajos globales*: clic en el campo y pulsa la
combinación; la ✕ lo desactiva. Cada atajo muestra si está **activo** o si otra
aplicación ya lo usa. Se exige Ctrl, Alt o Win (salvo F1–F24) para no robarle
teclas al juego. AimDot usa `RegisterHotKey` de Windows: no instala hooks de
teclado ni lee lo que escribes.

## Configuración

Se guarda sola (perfiles, perfil activo, posición, atajos y preferencias) en
`%APPDATA%\AimDot\config.json`, las imágenes en `%APPDATA%\AimDot\images` y la
captura de fondo en `%APPDATA%\AimDot\backgrounds`. Si
el archivo se daña, AimDot restaura los valores por defecto y conserva una copia
en `config.corrupta.json`. Los errores se anotan en `%APPDATA%\AimDot\aimdot.log`.

Para desinstalar: desactiva *Iniciar con Windows*, sal desde la bandeja, borra
`AimDot.exe` y, si quieres, la carpeta `%APPDATA%\AimDot`.

## Desarrollo

Requiere Windows 10/11 y Python 3.11 o superior. El entorno virtual se crea fuera
del proyecto para no sincronizarlo con OneDrive.

```powershell
python -m venv "$env:USERPROFILE\.venvs\AimDot"
```

```powershell
& "$env:USERPROFILE\.venvs\AimDot\Scripts\python.exe" -m pip install -r requirements.txt
```

Ejecutar desde el código:

```powershell
& "$env:USERPROFILE\.venvs\AimDot\Scripts\python.exe" main.py
```

Pruebas:

```powershell
& "$env:USERPROFILE\.venvs\AimDot\Scripts\python.exe" -m pytest -q
```

### Estructura

| Carpeta | Contenido |
|---|---|
| `main.py` | Arranque: tema, instancia única, bandeja y atajos |
| `core/` | Modelos, configuración, perfiles, presets, compartir, atajos, inicio con Windows |
| `overlay/` | Ventana transparente, dibujo de la mirilla y llamadas a Windows |
| `ui/` | Ventana de configuración, paneles, vista previa, bandeja y tema |
| `assets/` | Logo, icono y iconos del tema |
| `tests/` | Pruebas con pytest |

### Créditos de los fondos

Los fondos de la vista previa no usan imágenes: se generan con código en
`ui/scenes.py` (degradados, relieve fractal, niebla, luces y ruido). No incluyen
capturas ni recursos de Fortnite ni de ningún otro juego. La opción *Mi captura*
usa solo la imagen que elige el usuario y no sale de su equipo.

## Generar AimDot.exe

Desde la carpeta del proyecto, este script instala las dependencias, ejecuta las
pruebas y, si pasan, compila:

```powershell
.\build.ps1
```

Si PowerShell bloquea scripts, ejecútalo así:

```powershell
powershell -ExecutionPolicy Bypass -File .\build.ps1
```

O a mano, con el entorno ya preparado:

```powershell
& "$env:USERPROFILE\.venvs\AimDot\Scripts\python.exe" -m PyInstaller AimDot.spec --clean --noconfirm
```

El resultado es `dist\AimDot.exe` (unos 29 MB, un solo archivo, sin consola). La
receta está en `AimDot.spec`: incluye el icono y la versión, solo la traducción
al español de Qt, y excluye los módulos de Qt que no se usan. `build/` y `dist/`
no se suben al repositorio: el `.exe` se publica en *Releases*.

## Estado

- [x] Etapa 1: overlay básico transparente y click-through
- [x] Etapa 2: personalización
- [x] Etapa 3: perfiles
- [x] Etapa 4: atajos globales (Ctrl+Alt+H, Ctrl+Alt+→, Ctrl+Alt+←)
- [x] Etapa 5: interfaz final
- [x] Etapa 6: empaquetado (`AimDot.exe`)

# AimDot

Overlay de mirilla personalizable para Windows, pensado para juegos como Fortnite.

## Seguridad (anti-cheat)

AimDot es **solo una ventana externa transparente**. No inyecta DLL, no lee ni
escribe memoria de otros procesos, no engancha DirectX/Vulkan y no interactúa con
el proceso del juego. Aun así, no hay garantía de que un anti-cheat o un torneo
permita overlays de mirilla: revisa las reglas del juego antes de usarlo.

Usa el juego en **"Pantalla completa en ventana"**. En pantalla completa
exclusiva, una ventana externa puede no verse.

## Instalación para desarrollo

Requiere Windows 10/11 y Python 3.11 o superior. El entorno virtual se crea fuera
del proyecto para no sincronizarlo con OneDrive.

```powershell
python -m venv "$env:USERPROFILE\.venvs\AimDot"
```

```powershell
& "$env:USERPROFILE\.venvs\AimDot\Scripts\python.exe" -m pip install -r requirements.txt
```

## Ejecutar

```powershell
& "$env:USERPROFILE\.venvs\AimDot\Scripts\python.exe" main.py
```

Opciones: `--monitores`, `--monitor N`, `--offset-x N`, `--offset-y N`.
Para cerrar: icono de la bandeja → *Salir de AimDot*, o `Ctrl+C` en la consola.

## Pruebas

```powershell
& "$env:USERPROFILE\.venvs\AimDot\Scripts\python.exe" -m pytest -q
```

## Estado

- [x] Etapa 1: overlay básico transparente y click-through
- [ ] Etapa 2: personalización
- [ ] Etapa 3: perfiles
- [ ] Etapa 4: atajos globales (Ctrl+Alt+H, Ctrl+Alt+→, Ctrl+Alt+←)
- [ ] Etapa 5: interfaz final
- [ ] Etapa 6: empaquetado (`AimDot.exe`)

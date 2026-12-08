# Silux's documentation

Every document, by who it is for. The user guides are in English and
Spanish; most development documents are in Spanish, the project's original
language, and say so in their name or here.

## Using Silux

| English | Español | What is in it |
|---|---|---|
| [usage.md](usage.md) | [uso.md](uso.md) | The terminal, the report, running from source, permissions |
| [compatibility.md](compatibility.md) | [compatibilidad.md](compatibilidad.md) | Which AppImage, and the hardware Silux has been tested on |
| | [dependencias.md](dependencias.md) | What Silux uses from the system, and its package on each distribution |
| | [comprobar.md](comprobar.md) | The equivalent command for each datum, to check it by hand |

## Contributing

Start with [AGENTS.md](../AGENTS.md) (the rules and how work is done) and
[CONTRIBUTING.md](../CONTRIBUTING.md).

| Document | Language | What is in it |
|---|---|---|
| [engineering.md](engineering.md) | English | The design rules and what other people's machines taught |
| [arquitectura.md](arquitectura.md) | Spanish | How a datum travels, and every module commented |
| [convenciones.md](convenciones.md) | Spanish | Every convention and its why: commits, tests, language, public text, the CHANGELOG |
| [pendientes.md](pendientes.md) | Spanish | What is left to fix, by area |
| [equipos-probados.md](equipos-probados.md) | Spanish | What was validated against which part, and every dump in the suite |
| [empaquetado.md](empaquetado.md) | Spanish | The Python floor, the AppImages and their guards |
| [privilegios.md](privilegios.md) | Spanish | The privileged helper, pkexec and polkit |
| [rendimiento.md](rendimiento.md) | Spanish | What Silux costs, how it is measured and its targets |
| [decisiones/](decisiones/) | Spanish | The why of each decision that doesn't fit a comment |

## Reference

| Document | Language | What is in it |
|---|---|---|
| [hibridos.md](hibridos.md) | Spanish | Each hybrid processor family and what Silux shows of its cores |
| [kernel.md](kernel.md) | Spanish | Since which kernel version each datum exists |
| [nvml.md](nvml.md) | Spanish | Since which NVIDIA driver each NVML datum exists |
| [motores-de-graficas.md](motores-de-graficas.md) | Spanish | Which engine of each GPU can be measured, and where from |
| [benchmark.md](benchmark.md) | Spanish | The processor test: its score and its comparison |
| [prueba-de-memoria.md](prueba-de-memoria.md) | Spanish | The memory test, how to repeat it and its validation ([figures](prueba-de-memoria-cifras.md)) |
| [prueba-de-disco.md](prueba-de-disco.md) | Spanish | The disk test, how to repeat it with fio and its validation |

`capturas/` holds three screenshots made for the Portable Linux Apps page.
Nothing in the repository uses them; check what that page links to before
moving or removing them.

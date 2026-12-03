"""Generación de diagramas SVG de posturas para instrumentos de cuerdas."""
from html import escape


def _texto(valor) -> str:
    return escape(str(valor), quote=True)


def generar_diagrama_svg(postura, ancho: int = 230, alto: int = 310) -> str:
    """Devuelve un diagrama SVG autocontenido de una postura.

    La lista `trastes` se interpreta de la cuerda más grave a la más aguda.
    `-1` significa cuerda apagada, `0` cuerda al aire y un número positivo es
    el traste absoluto. `posicion` indica el traste base que se muestra.
    """
    cuerdas = max(1, int(postura.instrumento.cuerdas))
    trastes = list(postura.trastes or [])
    dedos = list(postura.dedos or [])
    posicion = max(1, int(postura.posicion or 1))

    izquierda, derecha = 42, ancho - 26
    arriba, abajo = 68, alto - 54
    espacio_cuerda = (derecha - izquierda) / max(1, cuerdas - 1)
    espacio_traste = (abajo - arriba) / 5

    def x_cuerda(indice: int) -> float:
        return izquierda + indice * espacio_cuerda

    def y_traste(traste_absoluto: int) -> float:
        return arriba + (traste_absoluto - posicion + 0.5) * espacio_traste

    partes = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{ancho}" height="{alto}" '
        f'viewBox="0 0 {ancho} {alto}" role="img" '
        f'aria-label="Diagrama de {_texto(postura.acorde.nombre)} en '
        f'{_texto(postura.instrumento.nombre)}">',
        '<rect width="100%" height="100%" rx="16" fill="#fffaf0"/>',
        f'<text x="{ancho / 2}" y="30" text-anchor="middle" '
        f'font-family="Georgia, serif" font-size="25" font-weight="700" '
        f'fill="#17223b">{_texto(postura.acorde.nombre)}</text>',
        f'<text x="{ancho / 2}" y="49" text-anchor="middle" '
        f'font-family="Arial, sans-serif" font-size="9" fill="#7b6d5b">'
        f'{_texto(postura.instrumento.nombre)}</text>',
        f'<text x="{izquierda - 16}" y="{arriba + espacio_traste * 0.8}" '
        f'text-anchor="middle" font-family="Arial, sans-serif" font-size="11" '
        f'fill="#b45309">{posicion}fr</text>',
    ]

    # Cejilla / barra
    if postura.cejilla and postura.cejilla_desde and postura.cejilla_hasta:
        desde = max(1, int(postura.cejilla_desde)) - 1
        hasta = min(cuerdas, int(postura.cejilla_hasta)) - 1
        if hasta >= desde:
            y = y_traste(int(postura.cejilla))
            partes.append(
                f'<rect x="{x_cuerda(desde) - 8}" y="{y - 7}" '
                f'width="{x_cuerda(hasta) - x_cuerda(desde) + 16}" height="14" '
                f'rx="7" fill="#e76f51" opacity="0.9"/>'
            )

    # Cuerdas
    for indice in range(cuerdas):
        x = x_cuerda(indice)
        partes.append(
            f'<line x1="{x}" y1="{arriba}" x2="{x}" y2="{abajo}" '
            f'stroke="#2b3247" stroke-width="1.8"/>'
        )

    # Trastes
    for indice in range(6):
        y = arriba + indice * espacio_traste
        grosor = 5 if (posicion == 1 and indice == 0) else 1.25
        partes.append(
            f'<line x1="{izquierda}" y1="{y}" x2="{derecha}" y2="{y}" '
            f'stroke="#2b3247" stroke-width="{grosor}"/>'
        )

    # Marcadores de cejilla y puntos
    for indice in range(cuerdas):
        traste = trastes[indice] if indice < len(trastes) else -1
        dedo = dedos[indice] if indice < len(dedos) else 0
        x = x_cuerda(indice)
        if traste == -1:
            partes.append(
                f'<text x="{x}" y="{arriba - 8}" text-anchor="middle" '
                f'font-family="Arial, sans-serif" font-size="14" '
                f'font-weight="700" fill="#a8a29e">×</text>'
            )
        elif traste == 0:
            partes.append(
                f'<circle cx="{x}" cy="{arriba - 14}" r="6" fill="none" '
                f'stroke="#2b3247" stroke-width="1.7"/>'
            )
        else:
            relativo = traste - posicion
            if 0 <= relativo < 5:
                y = y_traste(traste)
                partes.append(
                    f'<circle cx="{x}" cy="{y}" r="10" fill="#f4a261" '
                    f'stroke="#b45309" stroke-width="1"/>'
                )
                if dedo:
                    partes.append(
                        f'<text x="{x}" y="{y + 4}" text-anchor="middle" '
                        f'font-family="Arial, sans-serif" font-size="10" '
                        f'font-weight="700" fill="#17223b">{int(dedo)}</text>'
                    )

    # Nombre de la postura y dificultad
    partes.append(
        f'<text x="{ancho / 2}" y="{alto - 24}" text-anchor="middle" '
        f'font-family="Arial, sans-serif" font-size="10" fill="#7b6d5b">'
        f'{_texto(postura.nombre)}</text>'
    )
    partes.append(
        f'<text x="{ancho / 2}" y="{alto - 9}" text-anchor="middle" '
        f'font-family="Arial, sans-serif" font-size="9" fill="#b45309">'
        f'{_texto(postura.get_dificultad_display())}</text>'
    )
    partes.append('</svg>')
    return ''.join(partes)

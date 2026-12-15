"""Utilidades comunes: conversion entre texto y bits."""

from typing import List


def texto_a_bits(texto: str) -> List[int]:
    """Convierte texto a una lista de bits usando UTF-8."""
    return [(byte >> i) & 1 for byte in texto.encode("utf-8") for i in range(7, -1, -1)]


def bits_a_texto(bits: List[int]) -> str:
    """Convierte bits a texto UTF-8; los bytes invalidos se reemplazan por un caracter de sustitucion."""
    octetos = bytearray()
    for i in range(0, len(bits) - len(bits) % 8, 8):
        valor = 0
        for b in bits[i:i + 8]:
            valor = (valor << 1) | b
        octetos.append(valor)
    return octetos.decode("utf-8", errors="replace")

"""Fornitori di generazione immagini (sostituibili). Oggi: Cloudflare Workers AI."""
from .base import FornitoreImmagini, ImmagineGenerata
from .cloudflare import CloudflareWorkersAI

__all__ = ["FornitoreImmagini", "ImmagineGenerata", "CloudflareWorkersAI"]

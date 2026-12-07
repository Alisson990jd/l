#!/usr/bin/env python3
"""Busca ofertas na Vast.ai com muita banda de download e preço baixo.

Uso:
    export VAST_API_KEY="sua_chave"
    python3 vast_search.py --min-down 1000 --max-price 0.50 --top 20

Score = inet_down (Mb/s) / dph_total ($/h): quanto maior, melhor custo-benefício de rede.
"""
import argparse
import json
import os
import sys
import urllib.request

URL = "https://console.vast.ai/api/v0/bundles/"


def search(args, key):
    q = {
        "verified": {"eq": True},
        "rentable": {"eq": True},
        "external": {"eq": False},
        "type": "on-demand",
        "inet_down": {"gte": args.min_down},
        "dph_total": {"lte": args.max_price},
        "num_gpus": {"gte": args.min_gpus},
        "order": [["dph_total", "asc"]],
        "limit": args.limit,
    }
    if args.gpu:
        q["gpu_name"] = {"in": args.gpu}
    req = urllib.request.Request(
        URL,
        data=json.dumps(q).encode(),
        method="POST",
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r).get("offers", [])


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--min-down", type=float, default=500, help="download mínimo (Mb/s)")
    p.add_argument("--max-price", type=float, default=1.0, help="preço máximo ($/h)")
    p.add_argument("--min-gpus", type=int, default=1)
    p.add_argument("--gpu", nargs="*", help='ex.: --gpu "RTX 4090" "RTX 3090"')
    p.add_argument("--limit", type=int, default=500, help="ofertas puxadas da API")
    p.add_argument("--top", type=int, default=20, help="quantas mostrar")
    p.add_argument("--sort", choices=["score", "down", "price"], default="score")
    args = p.parse_args()

    key = os.environ.get("VAST_API_KEY")
    if not key:
        sys.exit("Defina VAST_API_KEY no ambiente.")

    offers = search(args, key)
    for o in offers:
        o["score"] = o["inet_down"] / o["dph_total"] if o.get("dph_total") else 0

    keyf = {
        "score": lambda o: -o["score"],
        "down": lambda o: -o["inet_down"],
        "price": lambda o: o["dph_total"],
    }[args.sort]
    offers.sort(key=keyf)

    print(f"{len(offers)} ofertas encontradas\n")
    print(f"{'ID':>9} {'GPU':<18} {'x':>2} {'$/h':>6} {'Down Mb/s':>10} {'Up Mb/s':>9} "
          f"{'Mb/s por $':>11} {'Local':<14}")
    for o in offers[: args.top]:
        print(f"{o['id']:>9} {o['gpu_name'][:18]:<18} {o['num_gpus']:>2} "
              f"{o['dph_total']:>6.3f} {o['inet_down']:>10.0f} {o['inet_up']:>9.0f} "
              f"{o['score']:>11.0f} {str(o.get('geolocation', ''))[:14]:<14}")


if __name__ == "__main__":
    main()

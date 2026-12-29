"""Comandos: futbol-ml publicar | entrenar | vision | predecir | api"""
import argparse
import json


def main() -> None:
    ap = argparse.ArgumentParser(prog="futbol-ml", description="Predicción de partidos de fútbol")
    sub = ap.add_subparsers(dest="orden", required=True)
    sub.add_parser("publicar", help="actualiza los datos y las predicciones de la app web")
    sub.add_parser("entrenar", help="descarga los datos, entrena y evalúa")
    sub.add_parser("vision", help="entrena la CNN de probabilidad de gol")
    p = sub.add_parser("predecir", help="predice un partido")
    p.add_argument("local")
    p.add_argument("visita")
    a = sub.add_parser("api", help="levanta la API y la página web")
    a.add_argument("--puerto", type=int, default=8000)
    a.add_argument("--host", default="127.0.0.1")
    args = ap.parse_args()

    if args.orden == "publicar":
        from .publicar import publicar

        publicar()
    elif args.orden == "entrenar":
        from .entrenar import entrenar

        informe = entrenar()
        for nombre, r in sorted(informe["prueba"].items(), key=lambda kv: kv[1]["log_loss"]):
            print(f"{nombre:32} log loss {r['log_loss']:.4f} | RPS {r['rps']:.4f} | acierto {r['acierto']:.1%}")
    elif args.orden == "vision":
        from .vision.entrenar import entrenar

        print(json.dumps(entrenar(), indent=2, ensure_ascii=False))
    elif args.orden == "predecir":
        from .predecir import Predictor

        try:
            print(json.dumps(Predictor().predecir(args.local, args.visita), indent=2, ensure_ascii=False))
        except ValueError as e:
            ap.error(str(e))
    else:
        import uvicorn

        uvicorn.run("futbol_ml.api:app", host=args.host, port=args.puerto)


if __name__ == "__main__":
    main()

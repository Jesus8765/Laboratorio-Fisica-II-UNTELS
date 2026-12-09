"""CLI del núcleo: python -m elasticidad --output datos/demo."""
import argparse
import json
from pathlib import Path
from .simulation import run_sweep, validate_experiment
from .export import save_runs


def main():
    parser = argparse.ArgumentParser(description="Caso patrón y dataset de elasticidad de Joel")
    parser.add_argument("--output",type=Path,default=Path("datos/demo"))
    args = parser.parse_args()
    benchmark = validate_experiment()
    print(json.dumps(benchmark,ensure_ascii=False,indent=2))
    results = run_sweep(dict(material_id="steel",length_m=1,force_N=1000,area_m2=1e-4),
                        [0,500,1000,1500,2000],[50e-6,100e-6,200e-6])
    print(save_runs(results,args.output))
    return 0 if benchmark["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())

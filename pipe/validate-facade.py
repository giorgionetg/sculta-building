"""Validate facade JSON against its schema and generator checks."""
import argparse
import importlib.util
import json
from pathlib import Path
import sys

try:
    from jsonschema import Draft202012Validator
except ImportError:
    sys.exit("Install jsonschema to validate the facade contract.")

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "sculta_building"))
spec = importlib.util.spec_from_file_location("facade_generator", HERE.parent / "sculta_building" / "facade.py")
generator = importlib.util.module_from_spec(spec)
spec.loader.exec_module(generator)


def validate(config):
    schema = json.loads((HERE / "facade-contract.schema.json").read_text())
    Draft202012Validator.check_schema(schema)
    Draft202012Validator(schema).validate(config)
    generator.generate(config)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("config", type=Path)
    args = parser.parse_args()
    try:
        validate(json.loads(args.config.read_text()))
    except Exception as exc:
        sys.exit(f"Invalid facade input: {exc}")
    print("Facade input valid.")

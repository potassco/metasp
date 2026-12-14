"""
The command line parser for the project.
"""

import argparse
from argparse import ArgumentParser
from importlib import metadata
from pathlib import Path
from typing import Any, cast

import yaml
from rich.text import Text
from rich_argparse import ArgumentDefaultsRichHelpFormatter

from metasp.utils import logging_utils

__all__ = ["get_parser"]

VERSION = metadata.version("metasp")

ascii_art_metasp = Text(
    r"""
                     _
  _ __ ___     ___  | |_    __ _   ___   _ __
 | '_ ` _ \   / _ \ | __|  / _` | / __| | '_ \
 | | | | | | |  __/ | |_  | (_| | \__ \ | |_) |
 |_| |_| |_|  \___|  \__|  \__,_| |___/ | .__/
                                        |_|
    """,
    no_wrap=True,
    justify="left",
)

levels = [
    ("error", logging_utils.ERROR),
    ("warning", logging_utils.WARNING),
    ("info", logging_utils.INFO),
    ("debug", logging_utils.DEBUG),
]


def get(log_levels: list[tuple[str, int]], name: str) -> int | None:  # nocoverage
    """
    Get the integer value corresponding to the given level name.

    Args:
        log_levels (list): A list of tuples containing level names and their corresponding integer values.
        name (str): The name of the level to retrieve.

    Returns:
        int | None: The integer value of the level if found, otherwise None.
    """
    for key, val in log_levels:
        if key == name:
            return val
    return None


def load_config(path: str | Path, root_dir: str | Path | None = None) -> dict[str, Any]:
    """
    Load the configuration from a YAML file.

    Args:
        path (str | Path): The path to the configuration file.
        root_dir (str | Path | None): The root directory to resolve relative paths.

    Returns:
        dict: The loaded configuration with resolved paths.
    """
    if root_dir is not None:
        full_path = Path(root_dir) / path
    else:
        full_path = Path(path)

    config_dir = full_path.resolve().parent
    try:
        with open(full_path, encoding="utf-8") as f:
            config = yaml.safe_load(f) or {}
    except Exception:
        print(f"Error loading config file {path} from config path {config_dir}")
        raise

    for k, values in config.items():
        if isinstance(values, list):
            config[k] = [
                str((config_dir / v).resolve()) if v.endswith(".lp") or v.endswith(".py") else v for v in values
            ]
    return {k.replace("-", "_"): v for k, v in config.items()}


def parse_constants(arguments: list[str]) -> dict[str, str]:
    """
    Parse constants from the command line arguments.
    We need these constrants in both steps and since we can't fork the control object,
    we parse them here.

    Args:
        arguments (list): The command line arguments.
    Returns:
        list: A list of constants in the form <id>=<term>.
    """
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument(
        "-c",
        "--const",
        action="append",
        help="Replace term occurrences of <id> with <term> (must have form <id>=<term>)",
        type=lambda s: s if "=" in s else parser.error("Constants must have form <id>=<term>"),
    )
    args, _ = parser.parse_known_args(arguments)
    input_consts = {c.split("=")[0]: c.split("=")[1] for c in args.const} if args.const else {}
    return input_consts


def get_parser() -> ArgumentParser:
    """
    Return the parser for command line options.
    """
    parser = ArgumentParser(
        prog="metasp",
        description=str(ascii_art_metasp + "\nFramework for metaprogramming in ASP."),
        formatter_class=ArgumentDefaultsRichHelpFormatter,
    )
    parser.add_argument("--version", "-v", action="version", version=f"%(prog)s {VERSION}")

    system_parser_output = parser.add_subparsers(
        dest="output",
        required=True,
        help="Available output options for the meta system.",
    )
    output_options = {
        "solve": "Solve the processed and reified input files with the meta encoding for the semantics.",
        "test": "Run the test cases defined in the test file. If no specific tests file is provided,"
        "all test files ending with .lp containing test definitions in current directory will be ran.",
        "transform": "Output the transformed first order program and run syntactic checks.",
        "reify": "Output the reification with extensions.",
        "ui": "User interface mode.",
    }
    for option, description in output_options.items():
        output_parser = system_parser_output.add_parser(
            option,
            help=description,
            formatter_class=ArgumentDefaultsRichHelpFormatter,
        )
        output_parser.add_argument(
            "files",
            nargs="*",
            help="Input file paths.",
        )
        output_parser.add_argument(
            "-c",
            "--const",
            action="append",
            help="Replace term occurrences of <id> with <term> (must have form <id>=<term>)",
            type=lambda s: s if "=" in s else parser.error("Constants must have form <id>=<term>"),
        )
        output_parser.add_argument(
            "--log",
            default="warning",
            choices=[val for _, val in levels],
            metavar=f"{{{','.join(key for key, _ in levels)}}}",
            help="Set log level",
            type=cast(Any, lambda name: get(levels, name)),
        )
        output_parser.add_argument(
            "--syntax-encoding",
            nargs="*",
            type=str,
            default=None,
            help="Syntax encoding defining the extended grammar. ",
            metavar="<file>",
        )
        output_parser.add_argument(
            "--meta-config",
            type=str,
            help="Optional path to metasp yaml configuration file,"
            "setting the arguments for the system (Use to avoid long command lines).",
        )
        output_parser.add_argument(
            "--viz-reify",
            help="Flag to enable visualization of the reified program."
            "Will open a png generated using clingraph. Only available when using the reify output option.",
            action="store_true",
        )

    return parser

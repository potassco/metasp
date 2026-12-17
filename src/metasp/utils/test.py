"""Test utilities for Metasp."""

import logging
import os
import sys
import textwrap
from enum import Enum, auto

from clingo import Model
from clingo.application import clingo_main

from metasp.app import APPS_BY_NAME, make_app
from metasp.utils.logging_utils import color
from metasp.utils.parser import parse_constants

log = logging.getLogger(__name__)

FORMAT = """
Expected format is the following set of line comments, starting by #TEST,
followed by a line with the command, and the list of expected models, each starting with "% -":

% #TEST
%  clingo --meta-config config.yml --const n=1
% - a b c
% - a b
"""


class TestStatus(Enum):
    """Enumeration for test status."""

    PENDING = auto()
    FAIL = auto()
    PASS = auto()


class StatusInfo:
    """Class to hold status information for a test."""

    def __init__(self, status: TestStatus, message: str | None = None):
        """Initialize the status info with a status and an optional message."""
        self.status = status
        self.message = message

    def __repr__(self) -> str:
        """Return a string representation of the status info."""
        if self.status == TestStatus.FAIL and self.message:
            return f"{self.status.name}({self.message})"
        return self.status.name


def find_test_files(current_path: str | None = None) -> list[str]:
    """
    Find all test files in the current directory and its subdirectories.
    Test files are identified by the .lp extension and contain test definitions.

    Args:
        current_path (Optional[str]): The path to start searching for test files. Defaults to the current
            working directory.

    Returns:
        list: A list of file paths to the test files
    """
    if current_path is None:
        current_path = os.getcwd()
    test_files = []
    for root, _, files in os.walk(current_path):
        if root.endswith("out"):  # Skip metasp output directory
            continue
        for file in files:
            if file.endswith(".lp"):
                relative_path = os.path.relpath(os.path.join(root, file), current_path)
                test_files.append(relative_path)
    return test_files


class TestMetasp:
    """Class representing a Metasp test case."""

    def __init__(
        self,
        file: str,
        system: str,
        command_line_args: list[str],
        expected_models: list[list[str]],
        name: str | None = None,
    ) -> None:
        """Initialize a Metasp test case with the given file, system, command line arguments, and expected models."""
        self.file = file
        self.system = system
        self.command_line_args = command_line_args
        self.expected_models = expected_models
        self.status = StatusInfo(TestStatus.PENDING)
        self.obtained_models: list[list[str]] = []
        self.test_name = name

    @property
    def root_dir(self) -> str:
        """Return the root directory of the test file."""
        return os.path.dirname(self.file)

    @property
    def name(self) -> str:
        """Return the name of the test file."""
        return self.file + (f" ({self.test_name})" if self.test_name else "")

    @property
    def file_name(self) -> str:
        """Return the name of the test file."""
        return os.path.basename(self.file)

    @property
    def passed(self) -> bool:
        """Return True if the test has passed, False otherwise."""
        return self.status.status == TestStatus.PASS

    @property
    def command_line_args_relative(self) -> list[str]:
        """Return the command line arguments with relative paths for .lp files."""
        args = []
        for arg in self.command_line_args:
            if not arg.endswith(".lp"):
                args.append(arg)
                continue
            if os.path.isabs(arg):
                args.append(arg)
                continue
            args.append(os.path.join(self.root_dir, arg))

        return args

    @classmethod
    def from_command_line_args(cls, args: list[str], current_path: str | None = None) -> list["TestMetasp"]:
        """
        Create test cases from command line arguments, searching for test files if none are provided.

        Args:
            args (list[str]): The command line arguments.
            current_path (Optional[str]): The path to start searching for test files if none are provided
                in the arguments.

        Returns:
            list: A list of TestMetasp instances.
        """
        test_files = [arg for arg in args if arg.endswith(".lp")]
        if len(test_files) == 0:
            log.info(
                "No test file provided in the command line arguments. Will search for test files in the current "
                "directory and its subdirectories."
            )
            test_files = find_test_files(current_path)
            if not test_files:
                log.error("No test files found in the current directory and its subdirectories.")
                raise ValueError("No test files found in the current directory and its subdirectories.")

        tests = []
        for file in test_files:
            tests.extend(cls.from_test_file(file))
        return tests

    @classmethod
    def from_test_file(cls, file_path: str) -> list["TestMetasp"]:
        """
        Create test cases from a test file.

        Args:
            file_path (str): The path to the test file.

        Returns:
            list: A list of TestMetasp instances.
        """
        # pylint: disable=too-many-branches
        # pylint: disable=too-many-statements
        args: list[str] = []
        expected_models: list[list[str]] = []
        reading_test = False
        reading_command = False
        system: str | None = None
        tests: list[TestMetasp] = []
        name: str | None = None
        with open(file_path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line == "":
                    continue
                if line.startswith("% #TEST"):
                    if reading_test:
                        if system is None:
                            raise ValueError("Test case is missing a system command.")
                        tests.append(
                            cls(
                                file=file_path,
                                system=system,
                                command_line_args=args,
                                expected_models=expected_models,
                                name=name,
                            )
                        )
                        expected_models = []
                        system = None
                        name = None
                    reading_test = True
                    reading_command = True
                    reading_test = True
                    name = line[8:].strip() or None
                    continue
                if reading_test and not line.startswith("%"):
                    log.error("Invalid test format in file %s", file_path)
                    log.error(FORMAT)
                    raise ValueError(
                        f"After the test all lines should be comments starting with '%'. Unexpected line: {line}"
                    )
                line = line.lstrip("%").strip()  # Remove leading '%' and any leading/trailing whitespace
                if reading_command:
                    command = line.split()
                    if not command:
                        raise ValueError("Test case is missing a system command.")
                    system = command[0]
                    args = command[1:]
                    if line.startswith("-"):
                        log.error("Invalid test format in file %s", file_path)
                        log.error(FORMAT)
                        raise ValueError(
                            "Unexpected line format in test file: command line arguments should be in a "
                            "single line after '% #TEST'."
                        )
                    if system not in APPS_BY_NAME:
                        log.error("Invalid test format in file %s", file_path)
                        log.error(FORMAT)
                        raise ValueError(f"Unknown system '{system}' in test file {file_path}.")
                    reading_command = False
                    continue
                if reading_test and line.startswith("-"):
                    expected_model = line[line.index("-") + 1 :].strip()  # Extract expected model after "-"
                    expected_models.append([s.replace("&", "__") for s in expected_model.split()])
                if reading_test and not line.startswith("-"):
                    log.error("Invalid test format in file %s", file_path)
                    log.error(FORMAT)
                    raise ValueError(f"Unexpected format in test file: {line}")

        if reading_test:
            if system is None:
                raise ValueError("Test case is missing a system command.")
            tests.append(
                cls(file=file_path, system=system, command_line_args=args, expected_models=expected_models, name=name)
            )
        return tests

    def print_fail(self, s: str) -> None:
        """Print a failure message to the standard output."""
        sys.stdout.write(s + "\n")

    def run(self, obtained_models: list[list[str]]) -> None:
        """
        Assert that the obtained models match the expected models.

        Args:
            obtained_models (list[list[str]]): The list of obtained models, where each model is a list of strings.
        """
        self.obtained_models = obtained_models
        log.info("Obtained models: %s", obtained_models)
        log.info("Expected models: %s", self.expected_models)
        if len(obtained_models) != len(self.expected_models):
            self.status = StatusInfo(
                TestStatus.FAIL,
                f"Number of obtained models ({len(obtained_models)}) "
                f"does not match expected ({len(self.expected_models)}).",
            )
            return

        remaining_models = obtained_models.copy()

        for expected_model in self.expected_models:
            found_match = False
            for obtained_model in remaining_models:
                if set(expected_model) == set(obtained_model):
                    found_match = True
                    remaining_models.remove(obtained_model)
                    break
            if not found_match:
                self.status = StatusInfo(
                    TestStatus.FAIL,
                    f"Expected model {expected_model} not found.",
                )
                return

        self.status = StatusInfo(TestStatus.PASS)

    def print_result(self) -> None:
        """Print the result of the test case to the standard output."""
        if self.status.status == TestStatus.PASS:
            print(color(f"✓ Test {self.name} passed.", "green"))
        elif self.status.status == TestStatus.PENDING:
            print(color(f"? Test {self.name} status is pending. No result to print.", "yellow"))
        elif self.status.status == TestStatus.FAIL:
            expected_models = "\n\t\t" + "\n\t\t".join([f"    - {' '.join(model)}" for model in self.expected_models])
            obtained_models = "\n\t\t" + "\n\t\t".join([f"    - {' '.join(model)}" for model in self.obtained_models])
            error_message = f"""
✗ Test {self.name} failed.\n
    Reason:          {self.status.message}
    Arguments:       {self.command_line_args_relative}
    Command:         {self.command}
    Expected models: {expected_models}
    Obtained models: {obtained_models}
            """
            print(color(textwrap.dedent(error_message), "red"))

    @property
    def command(self) -> str:
        """Return the command to run the test case using the Metasp solver."""
        relative_command = " ".join(self.command_line_args_relative)
        return f"cd {self.root_dir}; metasp solve {self.system} {relative_command} {self.file_name} 0"


def run_tests(command_line: list[str], current_path: str | None = None) -> bool:
    """
    Run Metasp tests based on the provided command line arguments and current path.

    Args:
        command_line (list[str]): The command line arguments for the tests.
        current_path (Optional[str]): The path to start searching for test files if none are provided in the arguments.

    Returns:
        bool: True if any test failed, False otherwise.
    """
    tests = TestMetasp.from_command_line_args(command_line, current_path=current_path)
    for test in tests:
        sep = "=" * 40
        print(color(f"\n{sep}\nRunning test '{test.name}'\n{sep}", "normal"))
        App_class = make_app(test.system)
        models: list[list[str]] = []

        # pylint: disable=dangerous-default-value
        def save_model(model: Model, obtained_models: list[list[str]] = models) -> None:
            obtained_models.append([str(s) for s in model.symbols(shown=True, theory=True)])

        args = test.command_line_args_relative + [test.file, "0"]
        constants_dict = parse_constants(args)
        result = clingo_main(
            App_class(constants=constants_dict, on_model=save_model, root_dir=test.root_dir),
            arguments=args,
        )
        if result not in [30, 20]:
            test.status = StatusInfo(TestStatus.FAIL, "UNKNOWN RESULT Check logs for errors. ")
        else:
            test.run(models)
        test.print_result()
    summary: list[str] = []
    for test in tests:
        if test.status.status == TestStatus.FAIL:
            summary.append(color("✗", "red"))
        if test.status.status == TestStatus.PASS:
            summary.append(color("✓", "green"))
        if test.status.status == TestStatus.PENDING:
            summary.append(color("?", "yellow"))
    fail = any(not test.passed for test in tests)
    print(color(f"\n-----------------------\nTEST Results: {' '.join(summary)}", "green" if not fail else "red"))
    return fail

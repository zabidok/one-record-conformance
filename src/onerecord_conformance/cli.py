from __future__ import annotations

import argparse
import sys
from importlib import resources

import pytest

from . import __version__
from .config import ConfigError, load_config
from . import plugin
from .plugin import PROFILES


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog='one-record-conformance',
        description='Run the ONE Record API conformance suite against a node.',
    )
    parser.add_argument('--version', action='version', version=__version__)
    commands = parser.add_subparsers(dest='command', required=True)
    run = commands.add_parser('run', help='run the suite against the node described by a YAML file')
    run.add_argument('node_config', help='YAML file describing the node under test')
    run.add_argument('--report-dir', default='report', help='where to write report.html and report.json (default: report)')
    run.add_argument('--profile', choices=sorted(PROFILES), default='all',
                     help='core: MUST only; recommended: MUST and SHOULD; all: everything (default)')
    run.add_argument('-k', dest='keyword', help='only run tests matching this pytest keyword expression')
    run.add_argument('-x', '--exitfirst', action='store_true', help='stop at the first failure')
    run.add_argument('pytest_args', nargs='*', help='extra pytest arguments, after --')
    args = parser.parse_args(argv)

    try:
        load_config(args.node_config)
    except (ConfigError, OSError) as error:
        print(f'one-record-conformance: {error}', file=sys.stderr)
        return 2

    suite = resources.files('onerecord_conformance') / 'suite'
    pytest_args = [
        str(suite),
        '-c', str(suite / 'pytest.ini'),
        '--rootdir', str(suite),
        '-p', 'no:cacheprovider',
        '--node-config', args.node_config,
        '--report-dir', args.report_dir,
        '--profile', args.profile,
        '-rfEs',
    ]
    if args.keyword:
        pytest_args += ['-k', args.keyword]
    if args.exitfirst:
        pytest_args.append('-x')
    pytest_args += args.pytest_args
    return int(pytest.main(pytest_args, plugins=[plugin]))


if __name__ == '__main__':
    sys.exit(main())

#!/usr/bin/env python3

# Copyright (c) 2027 Battelle Energy Alliance, LLC.  All rights reserved.

"""Regression tests for file-upload/prepare-upload-dirs.py.

The upload chroot's "files" directory is group-writable by the SFTP account, so
the optional subdirectories below it can be unlinked and replaced by that
account. prepare-upload-dirs.py runs as root during container startup, so it
must never follow an entry planted there.

Run with pytest, or directly.
"""

import os
import pathlib
import stat
import subprocess
import sys

import pytest

SCRIPT = (
    pathlib.Path(__file__).resolve().parents[2] / 'file-upload' / 'prepare-upload-dirs.py'
)

RELATIVE_DIRS = ('tmp', 'variants', 'tmp/spool')


def run(base, group=''):
    env = dict(os.environ)
    if group:
        env['PGROUP'] = group
    else:
        env.pop('PGROUP', None)
    return subprocess.run(
        [sys.executable, str(SCRIPT), str(base)],
        capture_output=True,
        text=True,
        env=env,
    )


@pytest.fixture
def tree(tmp_path):
    """An upload chroot layout plus a target outside it to attack."""
    chroot = tmp_path / 'chroot'
    files = chroot / 'files'
    files.mkdir(parents=True)
    chroot.chmod(0o755)
    files.chmod(0o775)

    victim = tmp_path / 'victim'
    victim.mkdir()
    victim.chmod(0o755)
    (victim / 'sentinel').write_text('do not touch\n')

    return files, victim


def mode_of(path):
    return stat.S_IMODE(os.lstat(path).st_mode)


def test_creates_missing_directories(tree):
    files, _ = tree
    assert run(files).returncode == 0
    for relative in RELATIVE_DIRS:
        target = files / relative
        assert target.is_dir(), f"{relative} was not created"
        assert mode_of(target) == 0o775


@pytest.mark.parametrize('planted', ['variants', 'tmp'])
def test_absolute_symlink_is_not_followed(tree, planted):
    """The advisory: a planted link must not have its target's mode changed."""
    files, victim = tree
    before = mode_of(victim)
    (files / planted).symlink_to(victim)

    result = run(files)

    assert result.returncode == 0
    assert mode_of(victim) == before, 'mode of the symlink target was changed'
    assert not (files / planted).is_symlink()
    assert (files / planted).is_dir()
    assert 'symbolic link' in result.stderr


def test_relative_symlink_is_not_followed(tree):
    files, victim = tree
    before = mode_of(victim)
    os.symlink('../../victim', files / 'variants')

    assert run(files).returncode == 0
    assert mode_of(victim) == before
    assert (files / 'variants').is_dir()


def test_symlink_to_a_file_is_not_followed(tree):
    files, victim = tree
    sentinel = victim / 'sentinel'
    before = mode_of(sentinel)
    (files / 'variants').symlink_to(sentinel)

    assert run(files).returncode == 0
    assert mode_of(sentinel) == before
    assert sentinel.read_text() == 'do not touch\n'
    assert (files / 'variants').is_dir()


def test_dangling_symlink_does_not_create_its_target(tree):
    files, victim = tree
    absent = victim.parent / 'absent'
    (files / 'variants').symlink_to(absent)

    assert run(files).returncode == 0
    assert not absent.exists()
    assert (files / 'variants').is_dir()


def test_planted_tmp_does_not_create_spool_outside(tree):
    """A planted "tmp" would otherwise redirect the tmp/spool path as well."""
    files, victim = tree
    (files / 'tmp').symlink_to(victim)

    assert run(files).returncode == 0
    assert not (victim / 'spool').exists()
    assert (files / 'tmp' / 'spool').is_dir()


def test_regular_file_is_replaced(tree):
    files, _ = tree
    (files / 'variants').write_text('not a directory\n')

    result = run(files)

    assert result.returncode == 0
    assert (files / 'variants').is_dir()
    assert 'regular file' in result.stderr


def test_existing_directory_mode_is_corrected(tree):
    files, _ = tree
    (files / 'variants').mkdir(mode=0o700)

    assert run(files).returncode == 0
    assert mode_of(files / 'variants') == 0o775


def test_uploads_are_preserved(tree):
    files, _ = tree
    assert run(files).returncode == 0

    (files / 'capture.pcap').write_text('pcap\n')
    (files / 'tmp' / 'inflight').write_text('partial\n')

    assert run(files).returncode == 0
    assert (files / 'capture.pcap').read_text() == 'pcap\n'
    assert (files / 'tmp' / 'inflight').read_text() == 'partial\n'


def test_idempotent(tree):
    files, _ = tree
    for _ in range(3):
        assert run(files).returncode == 0
    for relative in RELATIVE_DIRS:
        assert (files / relative).is_dir()
        assert mode_of(files / relative) == 0o775


def test_symlinked_base_is_refused(tree):
    """The base directory is opened O_NOFOLLOW too, even though the chroot
    above it is root-owned and 0755."""
    files, victim = tree
    before = mode_of(victim)
    link = files.parent / 'files-link'
    link.symlink_to(victim)

    result = run(link)

    assert result.returncode != 0
    assert mode_of(victim) == before


def test_missing_base_fails(tmp_path):
    result = run(tmp_path / 'nonexistent')
    assert result.returncode != 0
    assert 'ERROR' in result.stderr


def test_unresolvable_group_fails(tree):
    files, _ = tree
    result = run(files, group='no-such-group-cb0d6e')
    assert result.returncode != 0
    assert 'cannot resolve group' in result.stderr


def test_numeric_group_is_accepted(tree):
    files, _ = tree
    result = run(files, group=str(os.getgid()))
    assert result.returncode == 0
    assert os.lstat(files / 'variants').st_gid == os.getgid()


if __name__ == '__main__':
    sys.exit(pytest.main([__file__, '-v']))

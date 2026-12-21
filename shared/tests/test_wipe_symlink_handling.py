#!/usr/bin/env python3

# Copyright (c) 2027 Battelle Energy Alliance, LLC.  All rights reserved.

"""Regression tests for symlink handling in the wipe deletion helpers.

./scripts/wipe deletes from host directories that are bind-mounted into containers.
Anyone able to write to one of those trees, which for the upload directory includes an
SFTP uploader, can unlink a directory the wipe routine expects and leave a symlink under
the same name. Deletion runs with the privileges of whoever invoked the script, so a
followed link destroys unrelated files on the host.

These cover the helpers in malcolm_utils.py and the guard in control.py. The deletion
loop itself is exercised by test_wipe_bound_path_guard below, which mirrors the ordering
in control.py's stop(wipe=True).

Run with pytest, or directly.
"""

import os
import pathlib
import sys

import pytest

SCRIPTS = pathlib.Path(__file__).resolve().parents[2] / 'scripts'
sys.path.insert(0, str(SCRIPTS))

from malcolm_utils import (  # noqa: E402
    real_dir_within,
    RemoveEmptyFolders,
    rmtree_except,
)


@pytest.fixture
def tree(tmp_path):
    """A bind-mounted tree plus an unrelated target outside it to attack."""
    bind = tmp_path / 'pcap' / 'upload'
    (bind / 'tmp' / 'spool').mkdir(parents=True)
    (bind / 'capture.pcap').write_text('upload\n')

    victim = tmp_path / 'victim'
    (victim / 'nested').mkdir(parents=True)
    (victim / 'marker.txt').write_text('unrelated host file\n')
    (victim / 'nested' / 'marker.txt').write_text('nested unrelated host file\n')

    return bind, victim


# --------------------------------------------------------------------------- #
# rmtree_except
# --------------------------------------------------------------------------- #


def test_rmtree_except_removes_symlink_root_without_following(tree):
    """The reported case: rmtree_except started at a planted link."""
    bind, victim = tree
    planted = bind / 'variants'
    planted.symlink_to(victim)

    rmtree_except(str(planted), exclude_patterns=['.gitignore'], ignore_errors=True)

    assert (victim / 'marker.txt').exists(), 'deleted through the link'
    assert (victim / 'nested' / 'marker.txt').exists(), 'deleted through the link'
    assert not planted.exists(), 'planted link was left in place'
    assert not planted.is_symlink()


def test_rmtree_except_removes_relative_symlink_root(tree):
    bind, victim = tree
    planted = bind / 'variants'
    os.symlink(os.path.join('..', '..', 'victim'), planted)

    rmtree_except(str(planted), ignore_errors=True)

    assert (victim / 'marker.txt').exists()
    assert not planted.is_symlink()


def test_rmtree_except_removes_symlink_to_file(tree):
    bind, victim = tree
    target = victim / 'marker.txt'
    planted = bind / 'variants'
    planted.symlink_to(target)

    rmtree_except(str(planted), ignore_errors=True)

    assert target.exists()
    assert target.read_text() == 'unrelated host file\n'
    assert not planted.is_symlink()


def test_rmtree_except_still_clears_a_real_directory(tree):
    bind, _ = tree
    real = bind / 'variants'
    real.mkdir()
    (real / 'a.bin').write_text('x')
    (real / 'sub').mkdir()
    (real / 'sub' / 'b.bin').write_text('y')

    rmtree_except(str(real), exclude_patterns=['.gitignore'], ignore_errors=True)

    assert not real.exists()


def test_rmtree_except_still_honors_exclude_patterns(tree):
    bind, _ = tree
    real = bind / 'variants'
    real.mkdir()
    (real / '.gitignore').write_text('*\n')
    (real / 'a.bin').write_text('x')

    rmtree_except(str(real), exclude_patterns=['.gitignore'], ignore_errors=True)

    assert (real / '.gitignore').exists(), 'exclusion was lost'
    assert not (real / 'a.bin').exists()


def test_rmtree_except_does_not_descend_nested_links(tree):
    """os.walk's followlinks=False default; asserted so a rewrite cannot lose it."""
    bind, victim = tree
    real = bind / 'variants'
    real.mkdir()
    (real / 'link').symlink_to(victim)

    rmtree_except(str(real), ignore_errors=True)

    assert (victim / 'marker.txt').exists()


# --------------------------------------------------------------------------- #
# RemoveEmptyFolders
# --------------------------------------------------------------------------- #


def test_remove_empty_folders_refuses_symlink_root(tree):
    bind, victim = tree
    (victim / 'empty').mkdir()
    planted = bind / 'variants'
    planted.symlink_to(victim)

    RemoveEmptyFolders(str(planted), removeRoot=False)

    assert (victim / 'empty').is_dir(), 'followed the link root'
    assert planted.is_symlink(), 'RemoveEmptyFolders should not unlink; the caller decides'


def test_remove_empty_folders_does_not_recurse_into_a_link(tree):
    """This helper recurses itself, so it has no followlinks=False to inherit."""
    bind, victim = tree
    (victim / 'empty').mkdir()
    (bind / 'variants').mkdir()
    (bind / 'variants' / 'link').symlink_to(victim)

    RemoveEmptyFolders(str(bind), removeRoot=False)

    assert (victim / 'empty').is_dir(), 'recursed through a nested link'


def test_remove_empty_folders_still_removes_real_empty_dirs(tree):
    bind, _ = tree
    (bind / 'variants' / 'empty1').mkdir(parents=True)
    (bind / 'variants' / 'empty2' / 'nested').mkdir(parents=True)

    RemoveEmptyFolders(str(bind / 'variants'), removeRoot=False)

    assert (bind / 'variants').is_dir(), 'removeRoot=False was not honored'
    assert not (bind / 'variants' / 'empty1').exists()
    assert not (bind / 'variants' / 'empty2').exists()


# --------------------------------------------------------------------------- #
# real_dir_within
# --------------------------------------------------------------------------- #


def test_real_dir_within_accepts_a_contained_directory(tree):
    bind, _ = tree
    assert real_dir_within(str(bind), str(bind / 'tmp' / 'spool'))


def test_real_dir_within_accepts_the_base_itself(tree):
    bind, _ = tree
    assert real_dir_within(str(bind), str(bind))


def test_real_dir_within_rejects_a_symlink(tree):
    bind, victim = tree
    planted = bind / 'variants'
    planted.symlink_to(victim)
    assert not real_dir_within(str(bind), str(planted))


def test_real_dir_within_rejects_a_path_reached_through_a_linked_parent(tree):
    """A real directory below a planted parent link still resolves outside the base.

    This is the 'tmp' variant: tmp/spool is a genuine directory, so an islink() check
    on it alone passes. Only resolving the full path catches it.
    """
    import shutil

    bind, victim = tree
    (victim / 'spool').mkdir()
    shutil.rmtree(bind / 'tmp')
    (bind / 'tmp').symlink_to(victim)

    assert not real_dir_within(str(bind), str(bind / 'tmp' / 'spool'))


def test_real_dir_within_rejects_an_outside_directory(tree, tmp_path):
    bind, _ = tree
    outside = tmp_path / 'elsewhere'
    outside.mkdir()
    assert not real_dir_within(str(bind), str(outside))


def test_real_dir_within_rejects_a_file(tree):
    bind, _ = tree
    assert not real_dir_within(str(bind), str(bind / 'capture.pcap'))


def test_real_dir_within_rejects_a_missing_path(tree):
    bind, _ = tree
    assert not real_dir_within(str(bind), str(bind / 'absent'))


# --------------------------------------------------------------------------- #
# the guard as the wipe loop uses it
# --------------------------------------------------------------------------- #


def wipe_path_rejecting_link(base_path, path):
    """Mirror of control.py's WipePathRejectingLink.

    Duplicated rather than imported because control.py executes argument parsing and
    environment discovery at import time.
    """
    import logging

    rel_path = os.path.relpath(path, base_path)
    if rel_path.startswith(os.pardir):
        logging.warning(f'Refusing to delete "{path}", not under "{base_path}"')
        return False

    partial = base_path
    for component in [c for c in rel_path.split(os.sep) if c not in ('', os.curdir)]:
        partial = os.path.join(partial, component)
        if os.path.islink(partial):
            logging.warning(f'Refusing to delete through "{partial}"; removing the link')
            try:
                os.unlink(partial)
            except Exception:
                pass
            return False

    if not os.path.isdir(path):
        return False
    if not real_dir_within(base_path, path):
        logging.warning(f'Refusing to delete "{path}"')
        return False
    return True


@pytest.mark.parametrize('planted', ['variants', 'tmp'])
def test_wipe_bound_path_guard(tree, planted):
    """End to end over the two relative_dirs the upload entry wipes."""
    bind, victim = tree
    (victim / 'spool').mkdir()
    (victim / 'spool' / 'marker.txt').write_text('unrelated spool file\n')

    if planted == 'variants':
        (bind / 'variants').symlink_to(victim)
    else:
        import shutil

        shutil.rmtree(bind / 'tmp')
        (bind / 'tmp').symlink_to(victim)
        (bind / 'variants').mkdir()

    for rel_dir in (os.path.join('tmp', 'spool'), 'variants'):
        tmp_path_str = os.path.join(str(bind), rel_dir)
        if wipe_path_rejecting_link(str(bind), tmp_path_str):
            rmtree_except(tmp_path_str, exclude_patterns=['.gitignore'], ignore_errors=True)

    assert (victim / 'marker.txt').exists()
    assert (victim / 'nested' / 'marker.txt').exists()
    assert (victim / 'spool' / 'marker.txt').exists()
    assert not (bind / planted).is_symlink(), 'planted link should be removed'


def test_wipe_bound_path_guard_allows_normal_wipe(tree):
    bind, victim = tree
    real = bind / 'variants'
    real.mkdir()
    (real / 'upload.bin').write_text('x')

    for rel_dir in (os.path.join('tmp', 'spool'), 'variants'):
        tmp_path_str = os.path.join(str(bind), rel_dir)
        if wipe_path_rejecting_link(str(bind), tmp_path_str):
            rmtree_except(tmp_path_str, exclude_patterns=['.gitignore'], ignore_errors=True)

    assert not real.exists(), 'a normal wipe should still clear variants'
    assert not (bind / 'tmp' / 'spool').exists(), 'a normal wipe should still clear tmp/spool'
    assert (victim / 'marker.txt').exists()


if __name__ == '__main__':
    sys.exit(pytest.main([__file__, '-v']))

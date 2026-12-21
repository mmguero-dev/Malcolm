#!/usr/bin/env python3

# Copyright (c) 2027 Battelle Energy Alliance, LLC.  All rights reserved.

"""Prepare the upload directory tree without following symlinks.

The upload chroot's "files" directory is group-writable by PGROUP so that the
SFTP account (which is a member of that group) can write uploads into it. That
same group membership lets the SFTP account unlink and replace the optional
subdirectories below it ("tmp", "variants", "tmp/spool"), which are created on
demand rather than shipped in the image.

Those subdirectories cannot simply be created at build time: docker-compose
bind-mounts ./pcap/upload over the chroot's "files" directory, so anything the
image places inside it is masked by the mount at runtime.

This runs as root during container startup, so a path-based chown/chmod here
would follow an attacker-planted symlink out of the upload directory and apply
the ownership and mode change to its target. Every operation below is therefore
performed relative to an already-open directory descriptor, with O_NOFOLLOW, and
ownership/mode are set with fchown/fchmod on that descriptor rather than by
path. See docs/contributing-security-model.md, "Privileged file handling".

A non-directory (or a symlink) found where one of these directories belongs is
removed and replaced with a real directory, which is how pcap-monitor's
privileged upload watcher treats unexpected entries in a directory it consumes.
Anything that cannot be reconciled is a hard failure rather than a silently
ignored error.
"""

import errno
import grp
import os
import stat
import sys

# relative to the chroot's "files" directory; parents first
RELATIVE_DIRS = (
    'tmp',
    'variants',
    os.path.join('tmp', 'spool'),
)

DIR_MODE = 0o775

# bounded, because replacing an entry we just unlinked requires write access to
#   the parent directory, which the SFTP account has
MKDIR_ATTEMPTS = 10


def log(message):
    print(f"prepare-upload-dirs: {message}", file=sys.stderr, flush=True)


def resolve_gid(group):
    if not group:
        return -1
    try:
        return grp.getgrnam(group).gr_gid
    except KeyError:
        pass
    try:
        return int(group)
    except (TypeError, ValueError):
        log(f"ERROR: cannot resolve group {group!r}")
        sys.exit(1)


def open_directory(name, parent_fd):
    """Open name under parent_fd as a directory, refusing to traverse a symlink."""
    return os.open(
        name,
        os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | getattr(os, 'O_CLOEXEC', 0),
        dir_fd=parent_fd,
    )


def describe(mode):
    if stat.S_ISLNK(mode):
        return 'symbolic link'
    if stat.S_ISREG(mode):
        return 'regular file'
    if stat.S_ISDIR(mode):
        return 'directory'
    return 'non-regular entry'


def remove_entry(name, parent_fd, parent_label):
    """Remove a symlink or other non-directory entry standing in for a directory."""
    try:
        os.unlink(name, dir_fd=parent_fd)
    except OSError as err:
        if err.errno != errno.ENOENT:
            log(f"ERROR: cannot remove {parent_label}/{name}: {err.strerror}")
            sys.exit(1)


def ensure_directory(name, parent_fd, parent_label):
    """Return a descriptor for a real directory "name" under parent_fd.

    Replaces a symlink or other non-directory entry, and never follows one.
    """
    label = f"{parent_label}/{name}"

    for _ in range(MKDIR_ATTEMPTS):
        try:
            return open_directory(name, parent_fd)
        except OSError as err:
            # ELOOP: the entry is a symlink and O_NOFOLLOW refused it.
            # ENOTDIR: it exists but is not a directory.
            # ENOENT: it does not exist yet.
            # (bound to a local, since Python unbinds "err" when the block ends)
            open_errno = err.errno
            if open_errno not in (errno.ELOOP, errno.ENOTDIR, errno.ENOENT):
                log(f"ERROR: cannot open {label}: {err.strerror}")
                sys.exit(1)

        if open_errno in (errno.ELOOP, errno.ENOTDIR):
            try:
                found = os.lstat(name, dir_fd=parent_fd).st_mode
            except OSError:
                found = 0
            log(
                f"WARNING: {label} is a {describe(found)} where a directory is "
                "required; removing it. An entry of this kind here is not created "
                "by Malcolm and may indicate an attempt to redirect privileged "
                "startup operations outside the upload directory."
            )
            remove_entry(name, parent_fd, parent_label)

        try:
            os.mkdir(name, DIR_MODE, dir_fd=parent_fd)
        except OSError as err:
            if err.errno != errno.EEXIST:
                log(f"ERROR: cannot create {label}: {err.strerror}")
                sys.exit(1)
            # something took the name between the unlink and the mkdir; re-examine it

    log(f"ERROR: gave up trying to establish {label} as a directory")
    sys.exit(1)


def apply_ownership(fd, label, gid):
    try:
        if gid != -1:
            os.fchown(fd, -1, gid)
        os.fchmod(fd, DIR_MODE)
    except OSError as err:
        log(f"ERROR: cannot set ownership or mode on {label}: {err.strerror}")
        sys.exit(1)


def main():
    if len(sys.argv) != 2:
        log("usage: prepare-upload-dirs.py <upload-files-directory>")
        return 1

    base = sys.argv[1]
    gid = resolve_gid(os.environ.get('PGROUP', ''))

    # The chroot directory above this one is root-owned and 0755, so the base
    #   directory itself cannot be replaced by an SFTP user; opening it by path
    #   is safe. Everything below it is reached through this descriptor.
    try:
        base_fd = open_directory(base, None)
    except OSError as err:
        log(f"ERROR: cannot open {base}: {err.strerror}")
        return 1

    try:
        apply_ownership(base_fd, base, gid)

        open_fds = {'': base_fd}
        try:
            for relative in RELATIVE_DIRS:
                parent, _, name = relative.rpartition(os.sep)
                parent_fd = open_fds.get(parent)
                if parent_fd is None:
                    log(f"ERROR: parent of {relative} was not prepared first")
                    return 1

                parent_label = os.path.join(base, parent) if parent else base
                fd = ensure_directory(name, parent_fd, parent_label)
                open_fds[relative] = fd
                apply_ownership(fd, f"{parent_label}/{name}", gid)
        finally:
            for key, fd in open_fds.items():
                if key:
                    os.close(fd)
    finally:
        os.close(base_fd)

    return 0


if __name__ == '__main__':
    sys.exit(main())

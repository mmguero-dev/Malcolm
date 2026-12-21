#!/bin/bash

# Copyright (c) 2027 Battelle Energy Alliance, LLC.  All rights reserved.

if [[ -z $MALCOLM_USERNAME || -z $MALCOLM_PASSWORD ]]; then
  echo "Please set the SSH username and (openssl-encrypted then base64-encoded) password by adding the following arguments to docker run/create:"
  echo "  -e MALCOLM_USERNAME='...'"
  echo "  -e MALCOLM_PASSWORD='...'"
  exit 1
fi

if ! getent passwd "$MALCOLM_USERNAME" >/dev/null; then
  # Make sure every container gets its own SSH host keys the first time around
  rm -f /etc/ssh/ssh_host_*
  dpkg-reconfigure openssh-server

  useradd -g $PGROUP -d /var/www/upload/server/php/chroot -s /sbin/nologin "$MALCOLM_USERNAME"
  usermod --password "$(echo -n "$MALCOLM_PASSWORD" | base64 -d)" "$MALCOLM_USERNAME"

else
  echo "skipping one-time setup tasks" 1>&2
fi

# Prepare the upload directory tree. This runs on every start, not just the
#   first, because the bind-mounted upload directory persists across container
#   recreation and its contents are writable by the SFTP account.
#
#   The optional subdirectories (tmp, variants, tmp/spool) are created on demand
#   rather than shipped in the image, since docker-compose bind-mounts
#   ./pcap/upload over the chroot's "files" directory and would mask anything
#   the image placed inside it.
#
#   This is a separate script, and not a chown/chmod here, because it runs as
#   root: a path-based chown/chmod would follow a symlink planted in place of one
#   of those subdirectories by anyone who can write to the upload directory, and
#   apply the ownership and mode change to its target somewhere else in the
#   container. prepare-upload-dirs.py operates on directory descriptors opened
#   with O_NOFOLLOW instead. Note that "chown -h" alone would not be sufficient,
#   as the following chmod has no such option and would still dereference.
/usr/local/bin/prepare-upload-dirs.py /var/www/upload/server/php/chroot/files || exit 1

if [[ -n "${PCAP_UPLOAD_MAX_FILE_GB:-}" && "$PCAP_UPLOAD_MAX_FILE_GB" =~ ^[0-9]+$ ]]; then
  [[ -f /etc/nginx/sites-available/default ]] && sed -i -E "s/^(\s*client_max_body_size)\s+.*;/\1 ${PCAP_UPLOAD_MAX_FILE_GB}G;/" /etc/nginx/sites-available/default
  find /etc/php -type f -wholename "*/fpm/php.ini" -print0 | xargs -0 -r -l sed -i -E "s/^(\s*upload_max_filesize)\s*=.*/\1 = ${PCAP_UPLOAD_MAX_FILE_GB}G/"
  if [[ -f /var/www/upload/index.html ]]; then
    PCAP_UPLOAD_MAX_FILE_MB=$((PCAP_UPLOAD_MAX_FILE_GB * 1000))
    sed -i -E "s/^(\s*maxFileSize)\s*:.*,\s*$/\1: '${PCAP_UPLOAD_MAX_FILE_MB}MB',/" /var/www/upload/index.html
    sed -i -E "s/(Ready for file uploads)/\1 (up to ${PCAP_UPLOAD_MAX_FILE_GB}GB each)/" /var/www/upload/index.html
  fi
fi

exec "$@"

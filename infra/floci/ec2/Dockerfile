# Local only: the "AMI" of the Floci EC2 instance in make aws-local-test. Ubuntu 24.04 with
# systemd, like the real AMI; everything else is installed by the stack's user data.
# Floci runs this guest privileged, which is what lets it run its own Docker daemon.
FROM ubuntu:24.04@sha256:168a88cc61bdd95c8f871e3903d4e0a525e340c2b28a70dadd6d1503ecc7c391

ENV container=docker
RUN apt-get update \
    && apt-get install -y --no-install-recommends systemd systemd-sysv dbus ca-certificates curl iproute2 \
    && rm -rf /var/lib/apt/lists/* /usr/sbin/policy-rc.d

# The instance's own Docker daemon cannot put its overlay filesystem on an overlay filesystem.
VOLUME /var/lib/docker

STOPSIGNAL SIGRTMIN+3
CMD ["/sbin/init"]

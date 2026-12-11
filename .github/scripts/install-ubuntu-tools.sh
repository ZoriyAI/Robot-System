#!/bin/bash
set -euo pipefail

# Both guest jobs install Ubuntu archive packages on the Ubuntu 24.04 runner.
apt_options=(
  -o Dir::Etc::sourcelist=/etc/apt/sources.list.d/ubuntu.sources
  -o Dir::Etc::sourceparts=-
  -o Acquire::Retries=3
)
sudo apt-get "${apt_options[@]}" update
sudo apt-get "${apt_options[@]}" install --no-install-recommends -y "$@"

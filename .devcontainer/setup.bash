#!/bin/bash

sudo chmod 0777 /cache_volume/
mkdir -p $CCACHE_DIR
mkdir -p $VCPKG_DEFAULT_BINARY_CACHE
mkdir -p $UV_CACHE_DIR

uv sync --locked --python 3.13

uv run pre-commit install

uv run playwright install --only-shell --with-deps chromium

uv run plotly_get_chrome -y

git config commit.template .gitmessage

git config gpg.program gpg2
git config commit.gpgsign true
git config tag.gpgsign true

echo "source /usr/share/bash-completion/completions/git" >>~/.bashrc

echo "source /workspaces/numerical-collection-cpp/.devcontainer/set_num_threads.bash" >>~/.bashrc

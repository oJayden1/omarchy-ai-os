#!/usr/bin/env bash
# Omarchy AI OS — Interactive Bash configuration

[[ $- != *i* ]] && return

export PATH="$HOME/.local/bin:/usr/local/bin:$PATH"
export EDITOR="nvim"
export VISUAL="nvim"

alias ls='ls --color=auto'
alias ll='ls -la --color=auto'
alias grep='grep --color=auto'
alias install-os='sudo /usr/local/bin/install-to-disk'

if command -v starship >/dev/null 2>&1; then
    eval "$(starship init bash)"
fi

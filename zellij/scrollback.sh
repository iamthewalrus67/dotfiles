#!/bin/sh
# Zellij scrollback in nvim (Ctrl+Shift+E): the whole pane history, top to bottom.
# Move with vim keys or the mouse, select with v / V, then y copies to the clipboard
# and drops you back in the terminal. q (or Esc) closes without copying.
for file; do :; done   # zellij passes the dump file last
exec nvim -R -n \
    -c 'setlocal nonumber norelativenumber nolist nospell signcolumn=no' \
    -c 'set clipboard=unnamedplus laststatus=0 mouse=a' \
    -c 'nnoremap <buffer> q <cmd>qa!<CR>' \
    -c 'nnoremap <buffer> <Esc> <cmd>qa!<CR>' \
    -c 'autocmd TextYankPost * if v:event.operator ==# "y" | call timer_start(100, {-> execute("qa!")}) | endif' \
    -c 'normal! G' \
    "$file"

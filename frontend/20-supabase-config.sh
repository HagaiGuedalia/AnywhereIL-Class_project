#!/bin/sh
set -eu

config_file="/usr/share/nginx/html/supabase-config.js"
if [ -n "${SUPABASE_URL:-}" ] && [ -n "${SUPABASE_ANON_KEY:-}" ]; then
  encoded_url="$(printf '%s' "$SUPABASE_URL" | base64 | tr -d '\n')"
  encoded_key="$(printf '%s' "$SUPABASE_ANON_KEY" | base64 | tr -d '\n')"
  printf 'window.AII_SUPABASE_CONFIG = Object.freeze({ url: atob("%s"), anonKey: atob("%s") });\n' \
    "$encoded_url" "$encoded_key" > "$config_file"
else
  printf 'window.AII_SUPABASE_CONFIG = Object.freeze({ url: "", anonKey: "" });\n' \
    > "$config_file"
fi

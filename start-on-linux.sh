#!/bin/sh
# Starts JotAlong. Gets what it needs first, after asking. Works on Linux and on a Mac.
# Anything you add is passed on, for example: ./start-on-linux.sh doctor
cd "$(dirname "$0")" || exit 1

finish() {
    printf '\n%s\n' "$1"
    printf 'Press Enter to close. '
    read -r _
    exit "${2:-1}"
}

find_uv() {
    PATH="$PATH:$HOME/.local/bin:$HOME/.cargo/bin:/opt/homebrew/bin:/usr/local/bin"
    command -v uv >/dev/null 2>&1
}

if ! find_uv; then
    echo "JotAlong needs uv, a free tool from astral.sh that downloads Python and the other parts."
    printf 'Install uv now? [Y/n] '
    read -r answer
    case "$answer" in [Nn]*) finish "Nothing was installed." ;; esac
    if command -v curl >/dev/null 2>&1; then
        curl -LsSf https://astral.sh/uv/install.sh | sh
    else
        wget -qO- https://astral.sh/uv/install.sh | sh
    fi
    find_uv || finish "uv could not be installed. Check your internet connection and try again."
fi

last=$(cat .last-choice 2>/dev/null)
[ "$last" = 2 ] || last=1
echo
echo "How should JotAlong write your notes?"
echo "  1  Without AI: takes seconds and works on any computer"
echo "  2  With AI: explains in new words, needs Ollama and a model of about 3 GB"
printf 'Type 1 or 2, or press Enter for %s: ' "$last"
read -r choice
case "$choice" in 1 | 2) ;; *) choice=$last ;; esac
echo "$choice" >.last-choice

# The screen reader and speech recognition have no version for an Intel Mac or for macOS 14 and older.
extras="--extra ocr"
if [ "$(uname -s)" = Darwin ]; then
    if [ "$(uname -m)" = x86_64 ] || [ "$(sw_vers -productVersion | cut -d. -f1)" -lt 15 ]; then
        extras=""
        command -v tesseract >/dev/null 2>&1 ||
            echo "To read text from the screen on this Mac, install Homebrew and run: brew install tesseract"
    fi
fi

if [ -n "$extras" ]; then
    last=$(cat .last-listen 2>/dev/null)
    [ "$last" = y ] || last=n
    echo
    echo "Captions give the best notes. Should JotAlong also be able to listen to videos that have none?"
    echo "It turns the sound into text on this computer. The first time, it downloads about 250 MB more."
    printf 'Type y or n, or press Enter for %s: ' "$last"
    read -r listen
    case "$listen" in [Yy]*) listen=y ;; [Nn]*) listen=n ;; *) listen=$last ;; esac
    echo "$listen" >.last-listen
    [ "$listen" = n ] || extras="$extras --extra whisper"
fi

edition=jotalong-basic
program=jotalong
if [ "$choice" = 2 ]; then
    edition=jotalong-ai
    program=jotalong-ai
    if ! command -v ollama >/dev/null 2>&1; then
        finish "Install Ollama from https://ollama.com/download and open it. Then start JotAlong again."
    fi
    models=$(ollama list 2>/dev/null) || finish "Ollama is not running. Open it, then start JotAlong again."
    if [ "$(printf '%s\n' "$models" | wc -l)" -lt 2 ]; then
        printf 'Download the model qwen3.5:4b, about 3 GB? It needs more than 8 GB of memory. [Y/n] '
        read -r answer
        case "$answer" in
        [Nn]*) finish "Choose a model from docs/hardware.md, then start JotAlong again." ;;
        esac
        ollama pull qwen3.5:4b || finish "The model could not be downloaded. Try again."
    fi
fi

echo
echo "Starting. The first time takes a few minutes, because it downloads what it needs."
echo "Leave this window open while you watch. Closing it stops JotAlong."
echo
# shellcheck disable=SC2086
uv run --package "$edition" $extras "$program" "$@"
code=$?
[ "$code" -eq 0 ] || [ "$code" -eq 130 ] || finish "JotAlong stopped with an error. The lines above say why." "$code"

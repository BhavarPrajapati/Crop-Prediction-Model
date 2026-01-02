set -euo pipefail
DIR="$(cd "$(dirname "$0")/.." && pwd)/static/images"
mkdir -p "$DIR"

declare -a CROPS=(
  "rice"
  "maize"
  "chickpea"
  "kidneybeans"
  "mungbean"
  "mothbeans"
  "lentil"
  "blackgram"
  "cotton"
  "grapes"
  "watermelon"
  "mango"
  "banana"
  "orange"
  "coffee"
)

for c in "${CROPS[@]}"; do
  out="$DIR/${c}.jpg"
  echo "Downloading $c -> $out"
  curl -sSL "https://source.unsplash.com/900x600/?${c}" -o "$out"
done

echo "Done. Images saved to $DIR"

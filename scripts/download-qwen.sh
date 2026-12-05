#!/usr/bin/env bash
# 多連線分段下載（無 aria2）：24 段並行，支援續傳與重試
URL="https://modelscope.cn/models/bartowski/Qwen2.5-14B-Instruct-GGUF/resolve/master/Qwen2.5-14B-Instruct-Q4_K_M.gguf"
OUT="/home/allenwu/下载/Qwen2.5-14B-Instruct-Q4_K_M.gguf"
PARTS="/home/allenwu/下载/.qwen_parts"
N=24
mkdir -p "$PARTS"
SIZE=$(curl -sL -r 0-0 -D - -o /dev/null "$URL" | tr -d '\r' | grep -i '^content-range:' | tail -1 | sed 's#.*/##')
if [ -z "$SIZE" ] || [ "$SIZE" -lt 100000000 ]; then echo "SIZE unknown: $SIZE"; exit 1; fi
echo "total=$SIZE"
CHUNK=$(( (SIZE + N - 1) / N ))
for i in $(seq 0 $((N-1))); do
  S=$((i*CHUNK)); E=$((S+CHUNK-1)); [ $E -ge $SIZE ] && E=$((SIZE-1))
  P="$PARTS/part_$(printf '%02d' $i)"
  want=$((E-S+1))
  (
    for try in $(seq 1 40); do
      have=$(stat -c%s "$P" 2>/dev/null || echo 0)
      [ "$have" -ge "$want" ] && break
      curl -sfL --max-time 900 -r $((S+have))-$E -o "$P.tmp" "$URL" 2>/dev/null
      [ -f "$P.tmp" ] && cat "$P.tmp" >> "$P" && rm -f "$P.tmp"
      sleep 2
    done
  ) &
done
wait
: > "$OUT.tmp"
for i in $(seq 0 $((N-1))); do cat "$PARTS/part_$(printf '%02d' $i)" >> "$OUT.tmp"; done
mv "$OUT.tmp" "$OUT"
SZ=$(stat -c%s "$OUT")
echo "downloaded $SZ / $SIZE"
[ "$SZ" -eq "$SIZE" ] && rm -rf "$PARTS" && echo "DONE" || echo "SIZE MISMATCH"

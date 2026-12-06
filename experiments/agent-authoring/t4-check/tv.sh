#!/usr/bin/env bash
# usage: tv.sh FIELDS STEPS SEEDS -> per-seed exit codes for good and wrong models
f=$1; k=$2; n=$3; S=${SPOCK_BIN:-spock}
mkdir -p traces/$f-$k
good_fail=0; wrong_rej=0
for s in $(seq 1 $n); do
  t=traces/$f-$k/$s.jsonl
  sim/target/release/sim $s $k $f > $t 2>/dev/null
  $S trace good.spock $t > /dev/null 2>&1; g=$?
  $S trace wrong.spock $t > /dev/null 2>&1; w=$?
  [ $g -ne 0 ] && good_fail=$((good_fail+1)) && echo "GOOD FAIL seed $s exit $g"
  [ $w -eq 14 ] && wrong_rej=$((wrong_rej+1))
  [ $w -ne 0 ] && [ $w -ne 14 ] && echo "wrong seed $s odd exit $w"
done
echo "fields=$f steps=$k seeds=$n good_false_alarms=$good_fail wrong_rejected=$wrong_rej"

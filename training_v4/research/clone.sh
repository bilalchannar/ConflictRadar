n=$1; d=repos/${n/\//__}.git
[ -f $d/.ok ] && exit 0
rm -rf $d; git clone -q --bare https://github.com/$n.git $d 2>logs/clone_${n/\//__}.err && touch $d/.ok && echo "$(date +%T) $n $(du -sm $d|cut -f1)MB" >> logs/clone.log || echo "$(date +%T) FAIL $n" >> logs/clone.log

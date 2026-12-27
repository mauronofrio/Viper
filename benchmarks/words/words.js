const count = new Map();
for (let r = 0; r < 500000; r++) for (const w of ("the quick brown fox " + (r % 1000)).split(" ")) count.set(w, (count.get(w) || 0) + 1);
console.log(count.size + " " + count.get("the") + " " + count.get("7"));

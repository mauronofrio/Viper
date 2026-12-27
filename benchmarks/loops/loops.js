let s = 0;
for (let i = 0; i < 30000000; i++) s = (s + i * i) % 1000003;
console.log(s);

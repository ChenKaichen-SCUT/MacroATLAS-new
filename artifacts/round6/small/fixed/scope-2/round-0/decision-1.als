one sig Cell { b2, b3, b4, b6, b8, b10, b11: set Cell }
fact {
  ((some b4) <=> ((! (some b3)) && (! (some b2))))
  (! ((some b2) && (some b3)))
  (! ((some b4) <=> (some b6)))
  ((some b3) <=> (some b8))
  (! ((some b10) && (some b11)))
  (! ((! (some b11)) && (! (some b10))))
  (! ((some b4) && (some b11)))
  ((! ((! (some b3)) && (some b11))) && (! (some b10)))
  (! ((! (some b8)) && (! (some b6))))
  (! ((! (some b3)) && (! (some b2)) && (some b11)))
  (! ((! ((! ((! ((some b3) && (some b8))) && (! ((some b2) && (some b6))))) && (some b11))) && (! (some b10))))
  (! ((some b3) && ((! (some b4)) && (some b11))))
}
run {} for 1 Cell, 2 Int

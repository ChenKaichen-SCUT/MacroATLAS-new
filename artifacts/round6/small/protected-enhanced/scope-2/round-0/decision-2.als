one sig Cell { b2, b3, b4, b6, b8, b9, b13: set Cell }
fact {
  ((some b4) <=> ((! (some b3)) && (! (some b2))))
  (! ((some b2) && (some b3)))
  (! ((some b4) <=> (some b6)))
  (! ((some b8) && (some b9)))
  (! ((! (some b9)) && (! (some b8))))
  (! ((some b4) && (some b9)))
  (some b13)
  (! ((! (some b3)) && (some b13)))
  ((! ((! (some b9)) && (some b13))) && ((! ((! (some b13)) && (some b9))) && (! (some b8))))
  (some b6)
  (! ((! (some b3)) && (! (some b2)) && (some b9)))
  (! ((some b3) && ((! (some b13)) && (! (some b4)) && ((! (some b4)) && (some b9)))))
  (! ((! ((! ((! ((some b3) && (some b6))) && (! ((some b2) && (some b6))))) && (some b9))) && (! (some b8))))
  (! (some b6))
}
run {} for 1 Cell, 2 Int

RSUM  START 0
FIRST CLEAR A
      CLEAR X
      LDS   #3
      LDT   #9
LOOP  ADD   DATA,X
      ADDR  S,X
      COMPR X,T
      JLT   LOOP
      STA   RESULT
      RSUB
DATA  WORD  10
      WORD  20
      WORD  30
RESULT RESW 1
      END FIRST

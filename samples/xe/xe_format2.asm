XREG START 0
FIRST CLEAR A
      CLEAR X
      LDA   #5
      ADDR  A,X
      LDA   #3
      MULR  A,X
      RMO   X,A
      COMPR A,X
      STA   RESULT
      RSUB
RESULT RESW 1
      END FIRST

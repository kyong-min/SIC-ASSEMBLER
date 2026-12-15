RBASE START 0
FIRST +LDB  #FAR
      BASE  FAR
      LDA   #42
      STA   FAR
      RSUB
      RESB  3000
FAR   RESW  1
      NOBASE
      END FIRST

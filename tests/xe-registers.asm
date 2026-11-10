REGS START 0
FIRST CLEAR A
      CLEAR B
      CLEAR S
      CLEAR T
      CLEAR F
      TIXR X
      COMPR A,S
      RMO T,B
      SUBR L,A
      MULR S,T
      DIVR B,A
      SHIFTR T,1
      SVC 15
      FLOAT
      NORM
      HIO
      SIO
      TIO
      +LDA #1048575
      RSUB
      END FIRST

/PROG  GRI_GET_MODULE_RETURN_CODE	  Macro
/ATTR
OWNER		= MNEDITOR;
COMMENT		= "Module return R151";
PROG_SIZE	= 500;
CREATE		= DATE 25-01-07  TIME 18:00:00;
MODIFIED	= DATE 26-11-25  TIME 23:00:00;
FILE_NAME	= ;
VERSION		= 0;
LINE_COUNT	= 7;
MEMORY_SIZE	= 700;
PROTECT		= READ_WRITE;
TCD:  STACK_SIZE	= 0,
      TASK_PRIORITY	= 50,
      TIME_SLICE	= 0,
      BUSY_LAMP_OFF	= 0,
      ABORT_REQUEST	= 0,
      PAUSE_REQUEST	= 0;
DEFAULT_GROUP	= *,*,*,*,*;
CONTROL_CODE	= 00000000 00000000;
/MN
   1:  !Module return code (data_1) ;
   2:  !is in R[151] after an action ;
   3:  IF R[151:gri data 1]<>0,JMP LBL[1] ;
   4:  JMP LBL[2] ;
   5:  LBL[1:warn] ;
   6:  MESSAGE[Non-zero module return R151] ;
   7:  LBL[2:done] ;
/POS
/END

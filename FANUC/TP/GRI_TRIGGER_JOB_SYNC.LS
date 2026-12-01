/PROG  GRI_TRIGGER_JOB_SYNC      Macro
/ATTR
OWNER		= MNEDITOR;
COMMENT		= "Get pose from GRI job";
PROG_SIZE	= 800;
CREATE		= DATE 25-01-07  TIME 18:00:00;
MODIFIED	= DATE 25-01-07  TIME 22:30:00;
FILE_NAME	= ;
VERSION		= 0;
LINE_COUNT	= 26;
MEMORY_SIZE	= 1200;
PROTECT		= READ_WRITE;
TCD:  STACK_SIZE	= 0,
      TASK_PRIORITY	= 50,
      TIME_SLICE	= 0,
      BUSY_LAMP_OFF	= 0,
      ABORT_REQUEST	= 0,
      PAUSE_REQUEST	= 0;
DEFAULT_GROUP	= 1,*,*,*,*;
CONTROL_CODE	= 00000000 00000000;
/MN
   1:  !GRI Get Pose - Robot Programmer Interface ;
   2:  !Parameter: AR[1] = Job ID ;
   3:  !Dynamic args: set R[161..164] before ;
   4:  !the call (reset to 0 afterwards) ;
   5:  !Check if background ready ;
   6:  IF R[149:gri comm bit]<>0,JMP LBL[99] ;
   7:  !Send sync job request ;
   8:  R[142:gri param 0]=AR[1] ;
   9:  R[143:gri param 1]=0 ;
  10:  R[144:gri param 2]=0 ;
  11:  R[141:gri command]=2 ;
  12:  !Wait for command processing ;
  13:  WAIT R[141:gri command]=(-1) ;
  14:  WAIT R[148:gri processing]=0 ;
  15:  !0 = ok, 5 = ok, one data field missing ;
  16:  IF R[150:gri error code]=0,JMP LBL[10] ;
  17:  IF R[150:gri error code]=5,JMP LBL[10] ;
  18:  MESSAGE[GRI error, see R150/R151] ;
  19:  JMP LBL[20] ;
  20:  LBL[10] ;
  21:  !Success: PR[53] pose valid; counts in R[152]/R[153] ;
  22:  LBL[20] ;
  23:  END ;
  24:  LBL[99] ;
  25:  !Communication not ready ;
  26:  R[150:gri error code]=(-100) ;
/POS
/END 
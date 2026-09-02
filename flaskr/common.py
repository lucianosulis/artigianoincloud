from dateutil.easter import *

def isHoliday(year,month,dayNum):
    #Calcola tutte le festività civili italiane compresa Pasquetta
    #Include anche la festa patronale di Mapello (29 settembre) 
    easter_date = easter(year)
    easter_monday_date = easter_date + timedelta(days=1)
    easter_monday_dayNum = easter_monday_date.day
    easter_monday_Month = easter_monday_date.month

    if (month == 1 and dayNum == 1) or \
        (month == 1 and dayNum == 6) or \
        (month == 4 and dayNum == 25) or \
        (month == 5 and dayNum == 1) or \
        (month == 6 and dayNum == 2) or \
        (month == 8 and dayNum == 15) or \
        (month == 9 and dayNum == 29) or \
        (month == 11 and dayNum == 1) or \
        (month == 12 and dayNum == 8) or \
        (month == 12 and dayNum == 25) or \
        (month == 12 and dayNum == 26) or \
        (month == easter_monday_Month and dayNum == easter_monday_dayNum):
        isHoliday = True
    else:
        isHoliday = False
    
    #print("mese " + str(month) + " giorno " + str(dayNum))
    #print(str(isHoliday))
    return isHoliday
import trimesh
from check import bx, L
Z={
 'E22P_pady_gora':bx(-62.5,-42.0,42.65-4,42.65,13.1,17),  # pady 4-11 (od 2,61 mm od konca bez IPEX) + lut + przewod 4 mm
 'E22P_pady_dol':bx(-62.5,-42.0,66.65,66.65+4,13.1,17),   # pady 12-19 (20-22 przy IPEX nie lutujemy)
 'E22P_kondensator':bx(-58,-44,44,54,16.7,26.7),          # 470-1000uF fi10 lezacy na ekranie przy pinach 10/11
 'ESP_J1_luty':bx(-13.5,43,38.8-1.5,38.8+1.5,17.5,28.5), # piny + lut + zagiecie przewodu pod plytka
 'ESP_J3_luty':bx(-13.5,43,64.2-1.5,64.2+1.5,17.5,28.5),
 'INA_CH_luty':bx(38.5,70,-8.35-1.5,-8.35+1.5,16.3,18.3),
 'INA_I2C_luty':bx(45,64,19.7-1.5,19.7+1.5,16.3,18.3),
 'aku_P+':bx(2.2,8.3,-17.5,2.7,12,28),'aku_P-':bx(-89.8,-84.4,-20,5,12,28),
}
others=['cells','body','tray','esp','ina','lad','alA','alB','alC','flex','x_coax868','x_Nin','x_srubaMasy','x_lbySrub','x_opaski','x_IPEXwtyk','lid']
bad=0
for n,z in Z.items():
    for o in others:
        m=L(o); v=z.intersection(m,engine='manifold').volume
        if v>0.05: print('KOLIZJA',n,o,round(v,1)); bad+=1
print('strefy lutowania sprawdzone, kolizji:',bad)

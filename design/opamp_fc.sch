v {xschem version=3.4.8RC file_version=1.3
* opamp_fc -- folded-cascode first stage, NMOS common-source second stage
* (issue #4, spec/decision-records/0003-amplifier-topology.md).
*
* M1/M2 NMOS input pair (M1 gate = inn, M2 gate = inp), M5 tail.
* M3/M4 PMOS current sources, M3C/M4C PMOS cascodes (folding branches).
* M7/M8 NMOS mirror, M7C/M8C NMOS cascodes (M7 gate at the M3C drain).
* M9 NMOS second stage, M10 PMOS current source load.
* MB* bias from one external 10 uA current into ibias (sourced from vdd):
* MB1 reference; MB2/MBP PMOS mirror gate vbp; MB3/MBPC cascode gate vbpc;
* MB4/MBNC cascode gate vbnc.
*
* Cc and Rz are ideal placeholders: no capacitor or resistor is chosen here.
* Sizes are first-pass values for DC gain; not verified for noise, slew,
* swing, offset or any mismatch row.}
G {}
K {}
V {}
S {}
E {}
C {devices/iopin.sym} -600 -300 0 0 {name=p0 lab=vdd}
C {devices/iopin.sym} -600 -260 0 0 {name=p1 lab=vss}
C {devices/iopin.sym} -600 -220 0 0 {name=p2 lab=inn}
C {devices/iopin.sym} -600 -180 0 0 {name=p3 lab=inp}
C {devices/iopin.sym} -600 -140 0 0 {name=p4 lab=out}
C {devices/iopin.sym} -600 -100 0 0 {name=p5 lab=ibias}
C {sg13cmos5l_pr/sg13_lv_nmos.sym} 0 0 0 0 {name=M1
l=1.04u
w=60u
ng=6
m=1
mm_ok=1
model=sg13_lv_nmos
spiceprefix=X
}
C {devices/lab_pin.sym} 20 -30 0 0 {name=l1 sig_type=std_logic lab=f1}
C {devices/lab_pin.sym} -20 0 0 0 {name=l2 sig_type=std_logic lab=inn}
C {devices/lab_pin.sym} 20 30 0 0 {name=l3 sig_type=std_logic lab=tail}
C {devices/lab_pin.sym} 20 0 0 0 {name=l4 sig_type=std_logic lab=vss}
C {sg13cmos5l_pr/sg13_lv_nmos.sym} 160 0 0 0 {name=M2
l=1.04u
w=60u
ng=6
m=1
mm_ok=1
model=sg13_lv_nmos
spiceprefix=X
}
C {devices/lab_pin.sym} 180 -30 0 0 {name=l5 sig_type=std_logic lab=f2}
C {devices/lab_pin.sym} 140 0 0 0 {name=l6 sig_type=std_logic lab=inp}
C {devices/lab_pin.sym} 180 30 0 0 {name=l7 sig_type=std_logic lab=tail}
C {devices/lab_pin.sym} 180 0 0 0 {name=l8 sig_type=std_logic lab=vss}
C {sg13cmos5l_pr/sg13_lv_nmos.sym} 80 160 0 0 {name=M5
l=2.08u
w=12.5u
ng=2
m=4
mm_ok=1
model=sg13_lv_nmos
spiceprefix=X
}
C {devices/lab_pin.sym} 100 130 0 0 {name=l9 sig_type=std_logic lab=tail}
C {devices/lab_pin.sym} 60 160 0 0 {name=l10 sig_type=std_logic lab=ibias}
C {devices/lab_pin.sym} 100 190 0 0 {name=l11 sig_type=std_logic lab=vss}
C {devices/lab_pin.sym} 100 160 0 0 {name=l12 sig_type=std_logic lab=vss}
C {sg13cmos5l_pr/sg13_lv_pmos.sym} 360 -300 0 0 {name=M3
l=1.04u
w=6.6u
ng=1
m=4
mm_ok=1
model=sg13_lv_pmos
spiceprefix=X
}
C {devices/lab_pin.sym} 380 -330 0 0 {name=l13 sig_type=std_logic lab=vdd}
C {devices/lab_pin.sym} 340 -300 0 0 {name=l14 sig_type=std_logic lab=vbp}
C {devices/lab_pin.sym} 380 -270 0 0 {name=l15 sig_type=std_logic lab=f1}
C {devices/lab_pin.sym} 380 -300 0 0 {name=l16 sig_type=std_logic lab=vdd}
C {sg13cmos5l_pr/sg13_lv_pmos.sym} 520 -300 0 0 {name=M4
l=1.04u
w=6.6u
ng=1
m=4
mm_ok=1
model=sg13_lv_pmos
spiceprefix=X
}
C {devices/lab_pin.sym} 540 -330 0 0 {name=l17 sig_type=std_logic lab=vdd}
C {devices/lab_pin.sym} 500 -300 0 0 {name=l18 sig_type=std_logic lab=vbp}
C {devices/lab_pin.sym} 540 -270 0 0 {name=l19 sig_type=std_logic lab=f2}
C {devices/lab_pin.sym} 540 -300 0 0 {name=l20 sig_type=std_logic lab=vdd}
C {sg13cmos5l_pr/sg13_lv_pmos.sym} 360 -160 0 0 {name=M3C
l=0.52u
w=20u
ng=2
m=1
mm_ok=1
model=sg13_lv_pmos
spiceprefix=X
}
C {devices/lab_pin.sym} 380 -190 0 0 {name=l21 sig_type=std_logic lab=f1}
C {devices/lab_pin.sym} 340 -160 0 0 {name=l22 sig_type=std_logic lab=vbpc}
C {devices/lab_pin.sym} 380 -130 0 0 {name=l23 sig_type=std_logic lab=n1}
C {devices/lab_pin.sym} 380 -160 0 0 {name=l24 sig_type=std_logic lab=vdd}
C {sg13cmos5l_pr/sg13_lv_pmos.sym} 520 -160 0 0 {name=M4C
l=0.52u
w=20u
ng=2
m=1
mm_ok=1
model=sg13_lv_pmos
spiceprefix=X
}
C {devices/lab_pin.sym} 540 -190 0 0 {name=l25 sig_type=std_logic lab=f2}
C {devices/lab_pin.sym} 500 -160 0 0 {name=l26 sig_type=std_logic lab=vbpc}
C {devices/lab_pin.sym} 540 -130 0 0 {name=l27 sig_type=std_logic lab=o1}
C {devices/lab_pin.sym} 540 -160 0 0 {name=l28 sig_type=std_logic lab=vdd}
C {sg13cmos5l_pr/sg13_lv_nmos.sym} 360 0 0 0 {name=M7C
l=0.52u
w=10u
ng=1
m=1
mm_ok=1
model=sg13_lv_nmos
spiceprefix=X
}
C {devices/lab_pin.sym} 380 -30 0 0 {name=l29 sig_type=std_logic lab=n1}
C {devices/lab_pin.sym} 340 0 0 0 {name=l30 sig_type=std_logic lab=vbnc}
C {devices/lab_pin.sym} 380 30 0 0 {name=l31 sig_type=std_logic lab=c7}
C {devices/lab_pin.sym} 380 0 0 0 {name=l32 sig_type=std_logic lab=vss}
C {sg13cmos5l_pr/sg13_lv_nmos.sym} 520 0 0 0 {name=M8C
l=0.52u
w=10u
ng=1
m=1
mm_ok=1
model=sg13_lv_nmos
spiceprefix=X
}
C {devices/lab_pin.sym} 540 -30 0 0 {name=l33 sig_type=std_logic lab=o1}
C {devices/lab_pin.sym} 500 0 0 0 {name=l34 sig_type=std_logic lab=vbnc}
C {devices/lab_pin.sym} 540 30 0 0 {name=l35 sig_type=std_logic lab=c8}
C {devices/lab_pin.sym} 540 0 0 0 {name=l36 sig_type=std_logic lab=vss}
C {sg13cmos5l_pr/sg13_lv_nmos.sym} 360 160 0 0 {name=M7
l=2.08u
w=10u
ng=1
m=1
mm_ok=1
model=sg13_lv_nmos
spiceprefix=X
}
C {devices/lab_pin.sym} 380 130 0 0 {name=l37 sig_type=std_logic lab=c7}
C {devices/lab_pin.sym} 340 160 0 0 {name=l38 sig_type=std_logic lab=n1}
C {devices/lab_pin.sym} 380 190 0 0 {name=l39 sig_type=std_logic lab=vss}
C {devices/lab_pin.sym} 380 160 0 0 {name=l40 sig_type=std_logic lab=vss}
C {sg13cmos5l_pr/sg13_lv_nmos.sym} 520 160 0 0 {name=M8
l=2.08u
w=10u
ng=1
m=1
mm_ok=1
model=sg13_lv_nmos
spiceprefix=X
}
C {devices/lab_pin.sym} 540 130 0 0 {name=l41 sig_type=std_logic lab=c8}
C {devices/lab_pin.sym} 500 160 0 0 {name=l42 sig_type=std_logic lab=n1}
C {devices/lab_pin.sym} 540 190 0 0 {name=l43 sig_type=std_logic lab=vss}
C {devices/lab_pin.sym} 540 160 0 0 {name=l44 sig_type=std_logic lab=vss}
C {sg13cmos5l_pr/sg13_lv_pmos.sym} 720 -200 0 0 {name=M10
l=1.04u
w=7.5u
ng=1
m=5
mm_ok=1
model=sg13_lv_pmos
spiceprefix=X
}
C {devices/lab_pin.sym} 740 -230 0 0 {name=l45 sig_type=std_logic lab=vdd}
C {devices/lab_pin.sym} 700 -200 0 0 {name=l46 sig_type=std_logic lab=vbp}
C {devices/lab_pin.sym} 740 -170 0 0 {name=l47 sig_type=std_logic lab=out}
C {devices/lab_pin.sym} 740 -200 0 0 {name=l48 sig_type=std_logic lab=vdd}
C {sg13cmos5l_pr/sg13_lv_nmos.sym} 720 80 0 0 {name=M9
l=1.04u
w=8u
ng=1
m=1
mm_ok=1
model=sg13_lv_nmos
spiceprefix=X
}
C {devices/lab_pin.sym} 740 50 0 0 {name=l49 sig_type=std_logic lab=out}
C {devices/lab_pin.sym} 700 80 0 0 {name=l50 sig_type=std_logic lab=o1}
C {devices/lab_pin.sym} 740 110 0 0 {name=l51 sig_type=std_logic lab=vss}
C {devices/lab_pin.sym} 740 80 0 0 {name=l52 sig_type=std_logic lab=vss}
C {devices/capa.sym} 880 -80 0 0 {name=Cc value=2.5p m=1}
C {devices/lab_pin.sym} 880 -110 0 0 {name=l53 sig_type=std_logic lab=zc}
C {devices/lab_pin.sym} 880 -50 0 0 {name=l54 sig_type=std_logic lab=out}
C {devices/res.sym} 880 -180 0 0 {name=Rz value=3.5k m=1}
C {devices/lab_pin.sym} 880 -210 0 0 {name=l55 sig_type=std_logic lab=o1}
C {devices/lab_pin.sym} 880 -150 0 0 {name=l56 sig_type=std_logic lab=zc}
C {sg13cmos5l_pr/sg13_lv_nmos.sym} -400 160 0 0 {name=MB1
l=2.08u
w=12.5u
ng=2
m=2
mm_ok=1
model=sg13_lv_nmos
spiceprefix=X
}
C {devices/lab_pin.sym} -380 130 0 0 {name=l57 sig_type=std_logic lab=ibias}
C {devices/lab_pin.sym} -420 160 0 0 {name=l58 sig_type=std_logic lab=ibias}
C {devices/lab_pin.sym} -380 190 0 0 {name=l59 sig_type=std_logic lab=vss}
C {devices/lab_pin.sym} -380 160 0 0 {name=l60 sig_type=std_logic lab=vss}
C {sg13cmos5l_pr/sg13_lv_nmos.sym} -280 160 0 0 {name=MB2
l=2.08u
w=12.5u
ng=2
m=1
mm_ok=1
model=sg13_lv_nmos
spiceprefix=X
}
C {devices/lab_pin.sym} -260 130 0 0 {name=l61 sig_type=std_logic lab=vbp}
C {devices/lab_pin.sym} -300 160 0 0 {name=l62 sig_type=std_logic lab=ibias}
C {devices/lab_pin.sym} -260 190 0 0 {name=l63 sig_type=std_logic lab=vss}
C {devices/lab_pin.sym} -260 160 0 0 {name=l64 sig_type=std_logic lab=vss}
C {sg13cmos5l_pr/sg13_lv_pmos.sym} -280 -200 0 0 {name=MBP
l=1.04u
w=7.5u
ng=1
m=1
mm_ok=1
model=sg13_lv_pmos
spiceprefix=X
}
C {devices/lab_pin.sym} -260 -230 0 0 {name=l65 sig_type=std_logic lab=vdd}
C {devices/lab_pin.sym} -300 -200 0 0 {name=l66 sig_type=std_logic lab=vbp}
C {devices/lab_pin.sym} -260 -170 0 0 {name=l67 sig_type=std_logic lab=vbp}
C {devices/lab_pin.sym} -260 -200 0 0 {name=l68 sig_type=std_logic lab=vdd}
C {sg13cmos5l_pr/sg13_lv_nmos.sym} -160 160 0 0 {name=MB3
l=2.08u
w=12.5u
ng=2
m=1
mm_ok=1
model=sg13_lv_nmos
spiceprefix=X
}
C {devices/lab_pin.sym} -140 130 0 0 {name=l69 sig_type=std_logic lab=vbpc}
C {devices/lab_pin.sym} -180 160 0 0 {name=l70 sig_type=std_logic lab=ibias}
C {devices/lab_pin.sym} -140 190 0 0 {name=l71 sig_type=std_logic lab=vss}
C {devices/lab_pin.sym} -140 160 0 0 {name=l72 sig_type=std_logic lab=vss}
C {sg13cmos5l_pr/sg13_lv_pmos.sym} -160 -200 0 0 {name=MBPC
l=1.04u
w=1.2u
ng=1
m=1
mm_ok=1
model=sg13_lv_pmos
spiceprefix=X
}
C {devices/lab_pin.sym} -140 -230 0 0 {name=l73 sig_type=std_logic lab=vdd}
C {devices/lab_pin.sym} -180 -200 0 0 {name=l74 sig_type=std_logic lab=vbpc}
C {devices/lab_pin.sym} -140 -170 0 0 {name=l75 sig_type=std_logic lab=vbpc}
C {devices/lab_pin.sym} -140 -200 0 0 {name=l76 sig_type=std_logic lab=vdd}
C {sg13cmos5l_pr/sg13_lv_pmos.sym} -40 -200 0 0 {name=MB4
l=1.04u
w=7.5u
ng=1
m=1
mm_ok=1
model=sg13_lv_pmos
spiceprefix=X
}
C {devices/lab_pin.sym} -20 -230 0 0 {name=l77 sig_type=std_logic lab=vdd}
C {devices/lab_pin.sym} -60 -200 0 0 {name=l78 sig_type=std_logic lab=vbp}
C {devices/lab_pin.sym} -20 -170 0 0 {name=l79 sig_type=std_logic lab=vbnc}
C {devices/lab_pin.sym} -20 -200 0 0 {name=l80 sig_type=std_logic lab=vdd}
C {sg13cmos5l_pr/sg13_lv_nmos.sym} -40 160 0 0 {name=MBNC
l=2.08u
w=1.3u
ng=1
m=1
mm_ok=1
model=sg13_lv_nmos
spiceprefix=X
}
C {devices/lab_pin.sym} -20 130 0 0 {name=l81 sig_type=std_logic lab=vbnc}
C {devices/lab_pin.sym} -60 160 0 0 {name=l82 sig_type=std_logic lab=vbnc}
C {devices/lab_pin.sym} -20 190 0 0 {name=l83 sig_type=std_logic lab=vss}
C {devices/lab_pin.sym} -20 160 0 0 {name=l84 sig_type=std_logic lab=vss}

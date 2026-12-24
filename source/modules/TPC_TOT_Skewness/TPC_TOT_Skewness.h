#ifndef TPC_TOT_Skewness_h
#define TPC_TOT_Skewness_h 1

#include <anlnext/BasicModule.hh>
#include <string>
#include <vector>

#include <TH1.h>
#include <TH2.h>
#include <TTree.h>

#include "SaveFile.h"
#include "TPC_ReadData.h"

using namespace anlnext;

class TPC_TOT_Skewness : public BasicModule {
  DEFINE_ANL_MODULE(TPC_TOT_Skewness, 1.0);

 public:
  TPC_TOT_Skewness();
  ~TPC_TOT_Skewness();

  ANLStatus mod_define()     override;
  ANLStatus mod_initialize() override;
  ANLStatus mod_analyze()    override;
  ANLStatus mod_finalize()   override;

  const double* GetPe()        const { return Pe; }
  const double* GetVe()        const { return Ve; }
  double        GetLen()       const { return Len; }
  double        GetSkewnessX() const { return skewness_x; }
  double        GetSkewnessY() const { return skewness_y; }
  // track points (anode x cathode x clock coincidences) of this event [mm], filled with Pe (TOT_Pe_TRA)
  const std::vector<double>& GetCloudX() const { return caq0; }
  const std::vector<double>& GetCloudY() const { return caq1; }
  const std::vector<double>& GetCloudZ() const { return caq2; }
  unsigned      GetEventID()   const { return evt_id; }

 private:
  const TPC_ReadData* RawData = nullptr;

  // Parameters
  double Pitch_X;
  double Pitch_Y;
  double Pitch_Z;            // drift velocity [mm/clock] when there is no drift_velocity_file
  double TPC_Clock_Offset;   // clock of the electrons from the GEM plane, when there is no drift_velocity_file
  double Z_GEM;              // z of the GEM plane (distance from the uPIC) [mm]
  std::string DriftVelocityFile;
  bool   Flag_Pixel_Cut;
  bool   Flag_Save_Cloud;
  bool   TOT_Correction_On;    // false: one point per hit at its clock (no grouping, no TOT correction)
  double Coincidence_Window;   // max |clock_anode - clock_cathode| of a 3D point [clock]
  bool   Plane_Hits;           // true (SMILE_tool_box): skewness from the raw hits (TOT weighted), direction fit on
                               // the hits of each plane (x-z, y-z), sign from the raw anode hits.
                               // false: all three from the 3D points (anode x cathode coincidences)

  // Derived geometry
  double TPC_Pitch[3];
  int    TPC_STRIP_ALL;
  int    TPC_DEPTH;

  // Per-event results
  double Pe[3], Ve[3], Len;
  unsigned evt_id = 0;   // trigger counter of TPC_ReadData (Reconstruct/single_hit evt_id, PSA trig)
  double skewness_x, skewness_y;
  double Track_Min[3], Track_Max[3];
  int    NUM[2];

  std::vector<int>    str_a,   str_c;
  std::vector<double> corr_tot_a, corr_tot_c;
  std::vector<double> caq0, caq1, caq2;
  int can;
  // hits of each plane [mm] (Plane_Hits). Panels 0, 2: anode = x, cathode = y; panels 1, 3: anode = y, cathode = x
  std::vector<double> raw_x, raw_y, raw_az;        // raw hits (one per strip and clock): x, y, and z of the anode hits
  std::vector<double> pl_x, pl_xz, pl_y, pl_yz;     // TOT-corrected hits (one per strip run): (x, z) and (y, z)

  // Output objects
  TTree* tree_            = nullptr;
  TH1F*  h_flag_pixel_cut = nullptr;
  TH2F*  h_cut_pixel      = nullptr;
  TH2F*  TPC_Map_xz       = nullptr;
  TH2F*  TPC_Map_yz       = nullptr;

  void   ClearEvent();
  void   TOT_Correction();
  void   BuildPlaneHits();
  void   CalcSkewness();
  int    Komtan_3D_Coincidence(std::vector<double>* acp0,
                                std::vector<double>* acp1,
                                std::vector<double>* acp2);
  int    ConvertCloudPosition(int n,
           std::vector<double>& acp0, std::vector<double>& acp1, std::vector<double>& acp2,
           std::vector<double>& out0,  std::vector<double>& out1,  std::vector<double>& out2);
  void   TPC_Track_Recon();
  void   Calc_Len(std::vector<double>& p0,
                   std::vector<double>& p1,
                   std::vector<double>& p2);
  double Get_TPC_XYZ(int xyz, int val);
  double tot_corr0(int clock_max, int clock_min);
  double tot_corr1(int clock_max, int clock_min);
  int    PixelMask(short anode, short cathode);
};

#endif

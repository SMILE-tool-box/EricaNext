#ifndef TPC_Calibration_h
#define TPC_Calibration_h 1

#include <anlnext/BasicModule.hh>
#include <sstream>
#include <vector>
#include <TTree.h>

#include "SaveFile.h"
#include "TPC_ReadData.h"
#include "TPC_CalcFADC.h"
#include "EnergyCorrection.h"

using namespace anlnext;

class TPC_Calibration : public BasicModule {
  DEFINE_ANL_MODULE(TPC_Calibration, 1.0);

 public:
  TPC_Calibration();
  ~TPC_Calibration();

  ANLStatus mod_define() override;
  ANLStatus mod_initialize() override;
  ANLStatus mod_analyze() override;
  ANLStatus mod_finalize() override;

  double    Get_Energy()  const {return Energy;};

 private:
  static constexpr int  kStrips = 128*12;   // strips per side (TPC_ReadData Track_A/C x axis)
  static constexpr int  kClockBins = 1024;  // clock bins of Track_A/C; larger clocks share the overflow row
  struct Cell { int row; int strip; int count; };
  void BuildCells(const std::vector<TPC_ReadData::Hit>& hits, std::vector<Cell>& cells);
  std::vector<int>      cell_keys_;
  std::vector<Cell>     cells_a_, cells_c_;

  const TPC_ReadData       *RawData = nullptr;
  const TPC_CalcFADC       *Q_TPC = nullptr;

  int                   max_anode, max_cathode, max_clock;
  int                   Na, Nc;
  double                Energy;
  std::vector<int>      HitPanel;
  std::vector<double>   cal_a, cal_b;
  TH2D                 *Image_XY;
  // TH2D                 *Image_XYZ;
  TH2C                 *Coinci_A, *Coinci_C;
  std::string           PrmFile;
  std::string           energy_correction_file_;
  TPCEnergyCorrection   energy_correction_;
  TH1D*                 Spectrum_Gain = nullptr;
  bool                  no_cal_data;
  bool                  Coinci_TH;
  bool                  Image_XY_TH;
  bool                  Spectrum_TH;
  TH1D                 *Spectrum;
};

#endif

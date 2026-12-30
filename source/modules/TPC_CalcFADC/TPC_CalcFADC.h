#ifndef TPC_CalcFADC_h
#define TPC_CalcFADC_h 1

#include <anlnext/BasicModule.hh>
#include <sstream>
#include <thread>
#include <mutex>
#include <TMath.h>

#include "SaveFile.h"
#include "TPC_ReadData.h"

using namespace anlnext;

class TPC_CalcFADC : public BasicModule {
  DEFINE_ANL_MODULE(TPC_CalcFADC, 1.0);

 public:
  TPC_CalcFADC();
  ~TPC_CalcFADC();
  
  ANLStatus mod_define() override;
  ANLStatus mod_initialize() override;
  ANLStatus mod_analyze() override;
  ANLStatus mod_finalize() override;

  void      IntegWave(bool, unsigned);
  int       Get_Nadc_A()  const {
    int N = RawData->Get_AnodeID()->size();
    return 4 * N;
  };
  int       Get_Nadc_C()  const {
    int N = RawData->Get_CathodeID()->size();
    return 4 * N;
  };
  double    Get_Qanode(int ch)     const {return Q_anode[ch];};
  double    Get_Qcathode(int ch)   const {return Q_cathode[ch];};
  
 private:
  double           *Q_anode = nullptr, *Q_cathode = nullptr;
  double            base_window, threshold;
  
  const TPC_ReadData*          RawData = nullptr;
};

#endif

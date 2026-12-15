#ifndef TPC_ElectronDirectionPCA_h
#define TPC_ElectronDirectionPCA_h 1

#include <anlnext/BasicModule.hh>
#include <TTree.h>

#include "TPC_TOT_Skewness.h"

using namespace anlnext;

// Direction of the recoil electron from a 3D principal component analysis of the track points of
// TPC_TOT_Skewness within radius_mm of the scattering point Pe: the axis that minimises the summed squared
// perpendicular distances of the points (an orthogonal line fit, unlike the z(x), z(y) fits of TPC_TOT_Skewness).
// The sign points from Pe to the centroid of the points used. Reconstruct uses it with
// electron_direction = "TPC_ElectronDirectionPCA".
class TPC_ElectronDirectionPCA : public BasicModule {
  DEFINE_ANL_MODULE(TPC_ElectronDirectionPCA, 1.0);

 public:
  TPC_ElectronDirectionPCA();
  ~TPC_ElectronDirectionPCA();

  ANLStatus mod_define()     override;
  ANLStatus mod_initialize() override;
  ANLStatus mod_analyze()    override;

  const double* GetVe()      const { return Ve; }
  bool          HasVe()      const { return has_ve_ != 0; }

 private:
  const TPC_TOT_Skewness* TRA = nullptr;

  // Parameters
  double Radius;      // [mm]
  int    MinPoints;

  // Per-event results
  unsigned evt_id = 0;
  int    has_ve_ = 0;
  double Pe[3], Ve[3];
  int    n_used = 0;
  double eigen[3];       // eigenvalues of the covariance of the points used, descending [mm^2]
  double linearity = 0;  // eigen[0] / (eigen[0] + eigen[1] + eigen[2])
  double centroid_dist = 0;  // |centroid - Pe| [mm]

  TTree* tree_ = nullptr;

  void Clear();
};

#endif

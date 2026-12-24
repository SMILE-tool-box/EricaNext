#include "TPC_ElectronDirectionPCA.h"

#include <cmath>
#include <iostream>

#include <TMatrixDSym.h>
#include <TMatrixDSymEigen.h>
#include <TVectorD.h>

#include "SaveFile.h"

namespace {
const double SENTINEL = static_cast<double>(0xffffffffu);   // not reconstructed (as TPC_TOT_Skewness)
}

TPC_ElectronDirectionPCA::TPC_ElectronDirectionPCA() : Radius(10.0), MinPoints(3) {}

TPC_ElectronDirectionPCA::~TPC_ElectronDirectionPCA() {}

ANLStatus TPC_ElectronDirectionPCA::mod_define() {
  define_parameter("radius_mm",  &mod_class::Radius);
  define_parameter("min_points", &mod_class::MinPoints);
  return AS_OK;
}

ANLStatus TPC_ElectronDirectionPCA::mod_initialize() {
  if (!exist_module("TPC_TOT_Skewness")) {
    std::cerr << "TPC_ElectronDirectionPCA: needs TPC_TOT_Skewness (track points and Pe) before it in the chain" << std::endl;
    return AS_QUIT;
  }
  get_module("TPC_TOT_Skewness", &TRA);
  if (Radius <= 0. || MinPoints < 2) {
    std::cerr << "TPC_ElectronDirectionPCA: radius_mm must be > 0 and min_points >= 2" << std::endl;
    return AS_QUIT;
  }

  if (exist_module("SaveFile")) {
    SaveFile* sf = nullptr;
    get_module_NC("SaveFile", &sf);
    sf->cd();
    sf->GetDirectory()->mkdir("ElectronDirectionPCA");
    sf->GetDirectory()->cd("ElectronDirectionPCA");
    tree_ = new TTree("pca", "electron direction by 3D PCA around Pe");
    tree_->Branch("evt_id",        &evt_id,        "evt_id/i");
    tree_->Branch("has_ve",        &has_ve_,       "has_ve/I");
    tree_->Branch("Pe",            Pe,             "Pe[3]/D");
    tree_->Branch("Ve",            Ve,             "Ve[3]/D");
    tree_->Branch("n_used",        &n_used,        "n_used/I");
    tree_->Branch("eigen",         eigen,          "eigen[3]/D");
    tree_->Branch("linearity",     &linearity,     "linearity/D");
    tree_->Branch("centroid_dist", &centroid_dist, "centroid_dist/D");
  }
  define_evs("PCA_Ve");
  return AS_OK;
}

void TPC_ElectronDirectionPCA::Clear() {
  has_ve_ = 0; n_used = 0; linearity = 0.; centroid_dist = 0.;
  for (int i = 0; i < 3; i++) { Pe[i] = Ve[i] = SENTINEL; eigen[i] = 0.; }
}

ANLStatus TPC_ElectronDirectionPCA::mod_analyze() {
  Clear();
  evt_id = TRA->GetEventID();
  if (!evs("TOT_Pe_TRA")) {   // TPC_TOT_Skewness found no track: a row without a direction (same rows as tot_skewness)
    if (tree_) tree_->Fill();
    return AS_OK;
  }

  const double* pe = TRA->GetPe();
  for (int i = 0; i < 3; i++) Pe[i] = pe[i];
  const std::vector<double>& x = TRA->GetCloudX();
  const std::vector<double>& y = TRA->GetCloudY();
  const std::vector<double>& z = TRA->GetCloudZ();

  // points within the sphere of radius_mm around Pe
  double sum[3] = {0., 0., 0.};
  std::vector<int> use;
  for (std::size_t j = 0; j < x.size(); j++) {
    const double d[3] = {x[j] - Pe[0], y[j] - Pe[1], z[j] - Pe[2]};
    if (d[0]*d[0] + d[1]*d[1] + d[2]*d[2] <= Radius*Radius) {
      use.push_back(static_cast<int>(j));
      sum[0] += x[j]; sum[1] += y[j]; sum[2] += z[j];
    }
  }
  n_used = static_cast<int>(use.size());
  if (n_used >= MinPoints) {
    const double c[3] = {sum[0]/n_used, sum[1]/n_used, sum[2]/n_used};
    TMatrixDSym cov(3);
    for (int j : use) {
      const double d[3] = {x[j] - c[0], y[j] - c[1], z[j] - c[2]};
      for (int a = 0; a < 3; a++)
        for (int b = 0; b <= a; b++) cov(a, b) += d[a]*d[b] / n_used;
    }
    for (int a = 0; a < 3; a++)
      for (int b = 0; b < a; b++) cov(b, a) = cov(a, b);
    TMatrixDSymEigen eig(cov);
    const TVectorD&  val = eig.GetEigenValues();    // descending
    const TMatrixD&  vec = eig.GetEigenVectors();   // columns
    for (int i = 0; i < 3; i++) eigen[i] = val(i);
    const double trace = val(0) + val(1) + val(2);
    linearity = trace > 0. ? val(0) / trace : 0.;
    const double to_c[3] = {c[0] - Pe[0], c[1] - Pe[1], c[2] - Pe[2]};
    centroid_dist = std::sqrt(to_c[0]*to_c[0] + to_c[1]*to_c[1] + to_c[2]*to_c[2]);
    double v[3] = {vec(0, 0), vec(1, 0), vec(2, 0)};
    const double dot = v[0]*to_c[0] + v[1]*to_c[1] + v[2]*to_c[2];
    // a principal axis and a direction away from Pe are needed (all points on Pe: no direction)
    if (val(0) > 0. && dot != 0.) {
      const double s = dot > 0. ? 1. : -1.;
      for (int i = 0; i < 3; i++) Ve[i] = s * v[i];
      has_ve_ = 1;
      set_evs("PCA_Ve");
    }
  }
  if (tree_) tree_->Fill();
  return AS_OK;
}

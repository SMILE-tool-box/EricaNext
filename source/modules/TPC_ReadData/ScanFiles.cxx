#include "TPC_ReadData.h"

ANLStatus TPC_ReadData::ScanFiles(){
  ////////////////////////////////////////////////
  // Gigabit Iwaki board [ver 1, 3.1]
  Scan_Encoder();
  
  ////////////////////////////////////////////////
  // ClearPulse HA80256 [SMILE-2+]
  if(!TPC_Only){
    Scan_CP80256();
  }

  ////////////////////////////////////////////////
  if(N_anode.empty() && N_cathode.empty())
    return AS_QUIT;

  if(!TPC_Only && N_HA2p.empty())
    return AS_QUIT;
  
  return AS_OK;
}

std::string TPC_ReadData::FindDir(const std::string& filename){
  std::vector<std::string> dirs{DataDir};
  dirs.insert(dirs.end(), ExtraDataDirs.begin(), ExtraDataDirs.end());
  std::string found;
  for(const auto& d : dirs){
    const std::string path = d + "/" + filename;
    if(!std::filesystem::exists(path))  continue;
    // The DAQ makes a file for every enabled board when a run starts; a board that
    // sent nothing leaves it empty. Such a board has no event to synchronize with.
    std::error_code ec;
    if(std::filesystem::file_size(path, ec) == 0 && !ec){
      std::cerr << "TPC_ReadData: WARNING: " << path << " is empty; this board is not read" << std::endl;
      continue;
    }
    if(found.empty())  found = d;
    else  std::cerr << "TPC_ReadData: WARNING: " << filename << " is in " << found << " and " << d
                    << "; reading " << found << std::endl;
  }
  return found;
}

bool TPC_ReadData::FileExists(std::string filename){
  std::string fname = DataDir + "/" + filename;
  bool flag = std::filesystem::exists(fname);

  return flag;
}

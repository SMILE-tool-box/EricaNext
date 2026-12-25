#include "TPC_ReadData.h"

#include <algorithm>
#include <regex>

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
  // a missing file in the middle of a board's files, or a link to a missing file: the run
  // cannot be read completely (before, the board ended there and the run ended with exit code 0)
  if(scan_errors_)
    return AS_CRITICAL_ERROR_TO_FINALIZE;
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
    if(!std::filesystem::exists(path)){
      std::error_code ec;
      if(std::filesystem::is_symlink(path, ec)){   // exists() follows the link
        std::cerr << "TPC_ReadData: ERROR: " << path << " is a link to a file that does not exist" << std::endl;
        scan_errors_++;
      }
      continue;
    }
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

// Numbers of the files <prefix>_NNNNN.raw of one board in dir: they must be 00000, 00001, ... without
// a gap. last = the largest number. A gap (a file missing in the middle) is an error.
bool TPC_ReadData::CheckFileNumbers(const std::string& dir, const std::string& prefix, int& last){
  namespace fs = std::filesystem;
  static const std::regex re("_(\\d{5})\\.raw");
  std::vector<int> numbers;
  std::error_code ec;
  for(const auto& e : fs::directory_iterator(dir, ec)){
    const std::string name = e.path().filename().string();
    std::smatch m;
    if(name.compare(0, prefix.size(), prefix) != 0)  continue;
    const std::string rest = name.substr(prefix.size());
    if(std::regex_match(rest, m, re))  numbers.push_back(std::stoi(m[1]));
  }
  if(ec){
    std::cerr << "TPC_ReadData: ERROR: cannot list " << dir << " (" << ec.message() << ")" << std::endl;
    return false;
  }
  std::sort(numbers.begin(), numbers.end());
  last = numbers.empty() ? 0 : numbers.back();
  for(int i=0; i<(int)numbers.size(); i++){
    if(numbers[i] != i){
      char missing[16];
      snprintf(missing, sizeof(missing), "%05d", i);
      std::cerr << "TPC_ReadData: ERROR: " << dir << "/" << prefix << "_" << missing << ".raw is missing, but "
                << prefix << " has files with larger numbers" << std::endl;
      return false;
    }
  }
  return true;
}

bool TPC_ReadData::FileExists(std::string filename){
  std::string fname = DataDir + "/" + filename;
  bool flag = std::filesystem::exists(fname);

  return flag;
}

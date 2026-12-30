#include "SaveFile.h"
#include <algorithm>
#include <cstdio>
#include <iostream>
#include <mutex>
#include <vector>

using namespace anlnext;

namespace {
std::mutex& instance_mutex()
{
  static std::mutex mutex;
  return mutex;
}

std::vector<SaveFile*>& live_instances()
{
  static std::vector<SaveFile*> instances;
  return instances;
}
} // namespace

SaveFile::SaveFile() :
  m_FileName("output.root"), m_Compression(-1), m_RootFile()
{
  std::lock_guard<std::mutex> lock(instance_mutex());
  live_instances().push_back(this);
}

SaveFile::~SaveFile()
{
  CloseFile(false);
  std::lock_guard<std::mutex> lock(instance_mutex());
  auto& instances = live_instances();
  instances.erase(std::remove(instances.begin(), instances.end(), this), instances.end());
}

void SaveFile::CloseFile(bool write)
{
  if (!m_RootFile) {
    return;
  }
  if (m_RootFile->IsOpen()) {
    if (write) {
      std::cout << "SaveFile: saving data to ROOT file" << std::endl;
      m_RootFile->Write();
      std::cout << "SaveFile: closing ROOT file" << std::endl;
    }
    else {
      std::cout << "SaveFile: closing unfinalized ROOT file" << std::endl;
    }
    m_RootFile->Close();
    if (write) {
      std::cout << "SaveFile: ROOT file closed " << std::endl;
    }
  }
  m_RootFile.reset();
}

void SaveFile::CloseAllOpen()
{
  std::vector<SaveFile*> snapshot;
  {
    std::lock_guard<std::mutex> lock(instance_mutex());
    snapshot = live_instances();
  }
  for (SaveFile* sf : snapshot) {
    sf->CloseFile(false);
  }
}

ANLStatus SaveFile::mod_define()
{
  define_parameter("filename", &mod_class::m_FileName);
  set_parameter_description("Output file name");
  define_parameter("compression", &mod_class::m_Compression);
  set_parameter_description("ROOT compression setting, 100*algorithm+level (e.g. 505 = zstd 5); -1 = ROOT default");
  return AS_OK;
}

ANLStatus SaveFile::mod_initialize()
{
  CloseFile(false);
  if (m_Compression >= 0)
    m_RootFile.reset(new TFile(m_FileName.c_str(), "recreate", "", m_Compression));
  else
    m_RootFile.reset(new TFile(m_FileName.c_str(), "recreate"));
  if (!m_RootFile || m_RootFile->IsZombie() || !m_RootFile->IsOpen()) {
    std::cerr << "SaveFile: cannot create ROOT file: " << m_FileName << std::endl;
    CloseFile(false);
    return AS_QUIT;
  }
  
  return AS_OK;
}

ANLStatus SaveFile::mod_finalize()
{
  if (!m_RootFile || !m_RootFile->IsOpen()) {
    return AS_OK;
  }
  CloseFile(true);
  
  return AS_OK;
}

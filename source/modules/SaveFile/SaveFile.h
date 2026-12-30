/**
 * SaveData
 *
 * @author Hirokazu Odaka
 * @date 2008-04-30
 */

#ifndef SaveFile_H
#define SaveFile_H 1

#include <memory>
#include <string>

#include <anlnext/BasicModule.hh>
#include <TFile.h>

class SaveFile : public anlnext::BasicModule
{
  DEFINE_ANL_MODULE(SaveFile, 2.0);
public:
  SaveFile();
  ~SaveFile();
  
  anlnext::ANLStatus mod_define() override;
  anlnext::ANLStatus mod_initialize() override;
  anlnext::ANLStatus mod_finalize() override;

  TDirectory* GetDirectory()   { return m_RootFile ? m_RootFile->GetDirectory(0) : nullptr; }
  bool        cd()             { return m_RootFile ? m_RootFile->cd() : false; }
  std::string FileName() const { return m_FileName; }
  bool        IsOpen() const   { return m_RootFile && m_RootFile->IsOpen(); }
  void        CloseFile(bool write = false);
  static void CloseAllOpen();

private:
  std::string m_FileName;
  int m_Compression;
  std::unique_ptr<TFile> m_RootFile;
};

#endif

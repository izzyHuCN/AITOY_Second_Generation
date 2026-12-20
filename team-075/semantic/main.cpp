// Input: active parent index, a tab, English text. Outputs group index and route.
#include <iostream>
#include <string>
#include <cstdlib>
extern "C" int semantics75(const char*,int);
int main(){
 std::string line;
 while(std::getline(std::cin,line)){
    auto p=line.find('\t');
    if(p==std::string::npos || p==0 || p>2 || line.find_first_not_of("0123456789")!=p)return 2;
    const int parent=std::atoi(line.substr(0,p).c_str());
    const auto phrase=line.substr(p+1);
    if(parent>61||phrase.find('\0')!=std::string::npos)return 2;
    int result=semantics75(phrase.c_str(),parent);
    std::cout<<(result&255)<<" "<<(result>>8)<<"\n";
 }
 return 0;
}

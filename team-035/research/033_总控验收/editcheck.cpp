#include <algorithm>
#include <iostream>
#include <numeric>
#include <string>
#include <vector>
using namespace std;
int distance_dp(const string &x,const string &y){
 vector<int> v(y.size()+1);iota(v.begin(),v.end(),0);
 for(char a:x){
  int diag=v[0]++;
  for(size_t j=1;j<v.size();++j){
   int last=v[j];v[j]=min({v[j]+1,v[j-1]+1,diag+(a!=y[j-1])});diag=last;
  }
 }
 return v.back();
}
int main(){
 vector<string> bank(1000);for(auto &x:bank)if(!getline(cin,x)||x.empty())return 2;
 string s;
 while(getline(cin,s)){
  int best=0,den=1,num=2,tie=0;
  for(int i=0;i<1000;i++){
   int n=distance_dp(s,bank[i]),d=max(s.size(),bank[i].size());
   if(n*den<num*d){num=n;den=d;best=i;tie=1;}
   else if(n*den==num*d)tie++;
  }
  cout<<best<<" "<<tie<<" "<<num<<" "<<den<<"\n";
 }
}

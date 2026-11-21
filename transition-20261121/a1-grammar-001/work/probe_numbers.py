import sys
from pathlib import Path
BASE=Path(r'C:\AITOY_NEW\Second_Generation')
sys.path.insert(0,str(BASE/'transition-20261121'/'a1-grammar-001'/'work'/'new'/'english'))
sys.path.insert(1,str(BASE/'english'))
import media_names
for t in ['story one thousand','track two hundred forty','story nine hundred ninety nine','story one hundred and one','track two hundred','story one hundred']:
    print(t,'=>',media_names.catalog_number(t),'repair',media_names.catalog_number_repair(t))

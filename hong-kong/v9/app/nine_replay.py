"""Reproduce signed V9 evidence using the exact local observer."""
import runpy
from nine_public import install

def main():
    install()
    runpy.run_module('blind_verify',run_name='__main__')

if __name__=='__main__':main()

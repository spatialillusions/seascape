import seam_check,sys
a='6-33-19-10';b='6-34-19-10'
edge=seam_check.shared_edge(seam_check.parse_stem(a),seam_check.parse_stem(b))
ok,report=seam_check.check_depare('/work/native-revision/'+a+'-t13.fgb','/work/native-revision/'+b+'-t13.fgb',edge,10)
print('\n'.join(report),flush=True)
assert ok,'Native revised depth band seam mismatch'
print('NATIVE_REVISED_BAND_SEAM_PASSED',flush=True)

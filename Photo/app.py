from myclasses import write_watermark, decode_watermark
t = 4
path1 = f"C:/MyProj/Cursach/photo{t}.jpg"
text = 'C:/MyProj/Cursach/text.txt'
key_out = f'C:/MyProj/Cursach/key_out{t}.txt'
file_out = f'C:/MyProj/Cursach/out{t}.jpg'
watermark = f'C:/MyProj/Cursach/watermark{t}.txt'
# write_watermark(path1,text,key_out, file_out, strength=20,repeats=31,start_dqt=1,end_dqt=10,start_ac=8,end_ac=15)
decode_watermark(file_out, key_out, watermark)
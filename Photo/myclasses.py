import math
import random
import io
class jpg:
    def __init__(self, path):
        self.data = b''
        self.len_data = 0
        self.dqt_tables = {}
        self.dht_tables = {}
        self.sos = b''
        self.baseline = b''
        self.progressive = b''
        self.current = 0
        self.end_of_sos = 0
        self.dict_channels = {}
        self.number_mcu = 0
        self.rst = 0
        self.order = []
        self.mcu_list = []
        self.eof = False
        self.fit_mcu = []
        self.dht_encode = {}
        self.id_dht = []
        with open(path, 'rb') as file:
            self.data = file.read()
            self.len_data = len(self.data)
    
    def analyze(self):
        i = 0
        while i < len(self.data)-1:
            if self.data[i:i+2] == b'\xFF\xDB':
                length = int.from_bytes(self.data[i+2:i+4],'big')
                j = i+4                     #Мы на идентификаторе таблицы
                while j < i+2+length:
                    pq = self.data[j] >> 4
                    tq = self.data[j] & 0x0F
                    if pq == 0:
                        segment_len = 64
                    elif pq == 1:
                        segment_len = 128
                    else:
                        raise ValueError("Неверная точность DQT")
                    
                    segment = self.data[j+1:j+segment_len+1]
                    self.dqt_tables[tq] = segment
                    j += segment_len+1
                if j != i+2+length:
                    raise ValueError('Ошибка чтения таблиц квантования')
                i  += 2+length

            elif self.data[i:i+2] == b'\xFF\xC0':
                length = int.from_bytes(self.data[i+2:i+4],'big')
                segment = self.data[i+2:i+2+length]
                self.baseline = segment
                i  += 2+length
            elif self.data[i:i+2] == b'\xFF\xC2':
                length = int.from_bytes(self.data[i+2:i+4],'big')
                segment = self.data[i+2:i+2+length]
                self.progressive = segment
                i  += 2+length
            elif self.data[i:i+2] == b'\xFF\xC4':
                length = int.from_bytes(self.data[i+2:i+4],'big')
                j = i+4                     #Мы на идентификаторе таблицы
                while j < i+2+length:
                    summa = sum(self.data[j+1:j+17])
                    segment = self.data[j+1:j+17+summa]
                    self.dht_tables[self.data[j].to_bytes(1,'big')] = segment
                    j += 17 + summa
                if j != i+2+length:
                    raise ValueError('Ошибка чтения таблиц Хаффмана')
                i  += 2+length
            elif self.data[i:i+2] == b'\xFF\xDD':
                length = int.from_bytes(self.data[i+2:i+4],'big')
                segment = self.data[i+2:i+2+length]
                self.rst = int.from_bytes(segment[2:],'big')
                i += 2+length
            elif self.data[i:i+2] == b'\xFF\xDA':
                length = int.from_bytes(self.data[i+2:i+4],'big')
                segment = self.data[i+2:i+2+length]
                self.sos = segment
                self.current = i+2+length
                self.end_of_sos = i+2+length
                break
            else:
                i+= 1

    def parse(self):
        self.parse_dht()
        self.parse_dqt()
    def parse_dht(self):
        for i,el in self.dht_tables.items():
            h = self.huffman(el)
            h_my = self.my_huffman(el)
            self.dht_tables[i] = h
            if h != h_my:
                print('печалька')
            self.dht_encode[i] = {el: key for key, el in h.items()}
    def my_huffman(self, data):
        decode = {}
        count = [0]*16
        end = set()
        key = '0'
        for i in data[16:]:
            flag = True
            while flag:
                if(count[len(key)-1] < data[len(key)-1]) and (key not in decode):
                    decode[key] = i
                    count[len(key)-1] += 1
                    flag = False
                    end.add(key)
                elif (key in decode) or (key+'0' in end and key + '1' in end):
                    if key != '0':
                        end.add(key)
                        key = key[:-1]
                    else:
                        key = '1'
                elif count[len(key)-1] >= data[len(key)-1] and (key+'0' not in end or key + '1' not in end):
                    if (key+'0') not in end:
                        key += '0'
                    elif (key+'1' not in end):
                        key += '1'
        return decode
    def huffman(self, data):
        code = 0
        k = 0
        decode = {}
        for i, num_codes in enumerate(data[:16]):
            for j in range(num_codes):
                decode[format(code, f'0{i+1}b')] = data[16+k]
                code += 1
                k += 1
            code <<= 1
        return decode
    def parse_dqt(self):
        for key, el in self.dqt_tables.items():
            n = len(el)//64
            vector = [int.from_bytes(el[i:i+n], 'big') for i in range(0, 64*n,n)]
            self.dqt_tables[key] = vector 
    def next(self):
            if self.current < self.len_data-1:
                self.current += 1
            else:
                raise ValueError('Вы хотите выйти за границу списка')
    def watermark(self, data_bytes, strength=3, repeats=5):
        random.shuffle(self.fit_mcu)
        current = 0
        used_coeffs = []
        total_bits = len(data_bytes) * 8
        total_needed = total_bits * repeats
        if len(self.fit_mcu) < total_needed:
            raise ValueError(f'Недостаточно кандидатов: нужно {total_needed}, есть {len(self.fit_mcu)}')

        for byte in data_bytes:
            bits = byte_encode(byte)
            for bit in bits:
                direction = -1 if bit == 0 else 1
                for _ in range(repeats):
                    found = False
                    while current < len(self.fit_mcu):
                        id_mcu, id_block, id_ac, orig_ac, id_dht,Q= self.fit_mcu[current]
                        new_val = self.mcu_list[id_mcu][id_block][id_ac] + strength * direction
                        if self.analyze_ac(id_mcu, id_block, id_ac, id_dht, new_val):
                            self.mcu_list[id_mcu][id_block][id_ac] = new_val
                            used_coeffs.append((id_mcu, id_block, id_ac, orig_ac))
                            current += 1
                            found = True
                            break
                        else:
                            current += 1
                    if not found:
                        raise ValueError('Не удалось найти подходящий коэффициент для бита')
        if len(used_coeffs) != total_needed:
            raise ValueError(f'Нужно: {total_bits}, имеется: {len(used_coeffs)}')
        return used_coeffs, repeats, total_needed
    def analyze_ac(self, id_mcu, id_block, id_ac, id_dht, data):
        mcu_block = self.mcu_list[id_mcu][id_block]
        last_nonzero = 0
        for i in range(id_ac - 1, 0, -1):
            if mcu_block[i] != 0:
                last_nonzero = i
                break
        total_zeros = (id_ac - 1) - last_nonzero
        R = total_zeros % 16
        if data == 0:
            return False
        size = abs(data).bit_length()
        if size > 15:
            return False
        RS = (R << 4) | size
        return RS in self.dht_encode[id_dht]
    def mcu_analyze(self,a = 1, b = 30, start = 5, finish = 20):
        for id_mcu in range(len(self.mcu_list)):
            num = 0
            for id_channel in self.order:
                n = self.dict_channels[id_channel]['number'] #Число блоков канала в 1 MCU
                dqt = self.dict_channels[id_channel]['dqt']
                id_dht = (0x10 + self.dict_channels[id_channel]['ac_dht']).to_bytes(1, 'big')
                for number_block in range(n):
                    for i in range(start,finish):
                        Q = self.dqt_tables[dqt][i]
                        AC = self.mcu_list[id_mcu][num][i]
                        if (a <= Q <= b) and abs(AC) >= Q:
                            self.fit_mcu.append([id_mcu, num, i, AC, id_dht,Q])
                    num += 1    
class mcu:
    dc = None
    def __init__(self, jpeg):
        if not isinstance(jpeg, jpg):
            raise TypeError('На вход блока mcu передан не jpeg')
        self.jpeg = jpeg
        self.mcu_block = []
        if mcu.dc is None:
            mcu.dc = {i: 0 for i in jpeg.order}
    def restart(self): 
        self.dc = {i: 0 for i in self.jpeg.order}    
class mcu_baseline(mcu):
    def __init__(self, jpeg):
        super().__init__(jpeg)

    def add(self, reader):
        hope = self.jpeg.len_data - self.jpeg.current
        if hope == 2:
            self.jpeg.eof = True
            return
        elif hope < 2:
            raise EOFError('Надежда умирает последней')
        if not isinstance(reader, reader_baseline):
            raise TypeError('На вход функции mcu.add передан не reader')
        for id_channel in self.jpeg.order:
            n = self.jpeg.dict_channels[id_channel]['number'] #Число блоков канала в 1 MCU
            dc_dht = (0x00 + self.jpeg.dict_channels[id_channel]['dc_dht']).to_bytes(1, 'big') # Так как в таблицу dht ключи байтовые
            ac_dht = (0x10 + self.jpeg.dict_channels[id_channel]['ac_dht']).to_bytes(1, 'big')
            for number_block in range(n):
                dc_prev = decode_dc(reader, dc_dht)
                dc = self.dc[id_channel] + dc_prev
                self.dc[id_channel] = dc
                ac = decode_ac(reader, ac_dht)
                block = [dc] + ac
                self.mcu_block.append(block)
        self.jpeg.mcu_list.append(self.mcu_block)
class jpeg_baseline(jpg):
    def __init__(self, parent: jpg = None, path = None):
        if path is not None:
            super().__init__(path)
        elif parent is not None:
            self.__dict__.update(parent.__dict__)

    def parse(self):
        super().parse()
        self.parse_sof0()
        self.parse_sos()
    def parse_sof0(self):
        if self.baseline == b'':
            raise ValueError('Не встретился baseline')
        height = int.from_bytes(self.baseline[3:5],'big')
        width = int.from_bytes(self.baseline[5:7],'big')
        self.number_of_channels = self.baseline[7]
        max_h = 0
        max_v = 0
        for i in range(self.number_of_channels):
            h = (self.baseline[9+i*3] & 0xF0) >> 4
            v = self.baseline[9+i*3] & 0x0F
            self.dict_channels[self.baseline[8+i*3]] = \
            {
                'h': h,
                'v': v,
                'number': h*v,
                'dqt': self.baseline[10+i*3]
            }
            max_h = max(h,max_h)
            max_v = max(v,max_v)
        mcu_height = max_v*8
        mcu_width = max_h*8
        self.number_mcu = math.ceil(height/mcu_height)*math.ceil(width/mcu_width)
    def parse_sos(self):
        number = self.sos[2]
        for i in range(number):
            id = self.sos[3+2*i]
            dc_dht = (self.sos[4+2*i] & 0xF0) >> 4
            ac_dht = (self.sos[4+2*i] & 0x0F)
            self.order.append(id)
            self.dict_channels[id].update({'dc_dht': dc_dht, 'ac_dht': ac_dht})
        n = nod([self.dict_channels[i]['number'] for i in self.dict_channels.keys()])
        for i in self.dict_channels.keys():
            self.dict_channels[i]['number'] //= n
    def build_matrix(self):
        reader = reader_baseline(self)
        while not self.eof:
            mcu = mcu_baseline(self)    
            if reader.restart:
                mcu.restart()
                reader.restart = False
                print('1')
            mcu.add(reader)

class reader_baseline:
    def __init__(self, jpeg):
        if not isinstance(jpeg, jpeg_baseline):
            raise TypeError('На вход reader передан не mcu')
        self.bits = 0
        self.buffer_FF = False
        self.number = 0
        self.jpeg = jpeg
        self.restart = False
    def feed(self):
        current = self.jpeg.current
        byte = self.jpeg.data[current]
        if not (0 <= byte <= 255):
            raise ValueError('На вход feed поступил не 1 байт')
        if not self.buffer_FF:
            if byte == 255:
                self.buffer_FF = True
                self.jpeg.next()
            else:
                self.bits = (self.bits << 8) | byte
                self.number += 8
                self.jpeg.next()
        else:
            if byte == 0:
                self.bits = (self.bits << 8) | 255
                self.number += 8
                self.buffer_FF = False
                self.jpeg.next()
            elif 0xD0 <= byte <=0xD7:
                self.restart = True
                self.bits = 0
                self.number = 0
                self.buffer_FF = False
                self.jpeg.next()
            elif byte == 0xD9:
                self.jpeg.eof = True
            else:
                raise ValueError('В потоке после FF неожиданное значение')
    def ensure_bits(self, n):
        while self.number < n:
            if self.jpeg.eof:
                raise EOFError(f'{self.jpeg.data[self.jpeg.current]}, Конец файла не совпал с наполненным MCU')
            self.feed()
    def get_bits(self,n):
        self.ensure_bits(n)
        value = (self.bits >> (self.number-n)) & ((1 << n)-1)
        self.number -= n
        self.bits &= (1<<self.number) - 1
        return value
    def decode_huffman(self, id_dht):
        key = ''
        while not (key in self.jpeg.dht_tables[id_dht].keys()):
            key += str(self.get_bits(1))
        return self.jpeg.dht_tables[id_dht][key]


class writer_baseline:
    def __init__(self,jpeg, file):
        if not isinstance(jpeg, jpeg_baseline):
            raise TypeError('На вход writer передан не mcu')
        if not isinstance(file, io.BufferedWriter):
            raise TypeError('На вход writer передан не file')
        self.jpeg = jpeg
        self.file = file
        self.bits = 0
        self.number = 0
    def encode_dc(self, dc_prev,id_dht):
        if dc_prev == 0:
            size_dc = 0
        else:
            size_dc, amp = encode_extend(dc_prev)
        size_huff, huff_code = self.huffman_encode(size_dc, id_dht)
        self.put_bits(huff_code, size_huff)
        if size_dc>0:
            self.put_bits(amp,size_dc)
    def encode_ac(self, block, id_dht):
        zero_run = 0
        for i in range(1, 64):
            value = block[i]
            if value == 0:
                zero_run += 1
                if zero_run == 16:
                    size_huff, huff_code = self.huffman_encode(0xF0, id_dht)
                    self.put_bits(huff_code, size_huff)
                    zero_run = 0
            else:
                size, amp = encode_extend(value)
                RS = (zero_run << 4) | size
                size_huff, huff_code = self.huffman_encode(RS, id_dht)
                self.put_bits(huff_code, size_huff)
                self.put_bits(amp, size)
                zero_run = 0
        if zero_run > 0:
            size_huff, huff_code = self.huffman_encode(0x00, id_dht)
            self.put_bits(huff_code, size_huff)

    def huffman_encode(self, value, id_dht):
        el = self.jpeg.dht_encode[id_dht][value]
        return len(el), int(el,2)
    
    def put_bits(self, value, size):
        if value < 0:
            raise ValueError('На put_bits поступило отрицательное значение')

        for i in range(size - 1, -1, -1):
            bit = (value >> i) & 1
            self.bits = (self.bits << 1) | bit
            self.number += 1
            if self.number == 8:
                byte = self.bits & 0xFF
                self.write_byte(byte)
                self.bits = 0
                self.number = 0
    def write_byte(self, byte):
        self.file.write(byte.to_bytes(1, 'big'))
        if byte == 0xFF:
            self.file.write(b'\x00')
    def flush(self):
        if self.number > 0:
            byte = self.bits << (8 - self.number)
            self.write_byte(byte)
            self.bits = 0
            self.number = 0

    def encode_mcu(self):
        dc = {i: 0 for i in self.jpeg.order}
        rst_marker = 0
        count_mcu = len(self.jpeg.mcu_list)
        for id_mcu in range(count_mcu):
            block = 0
            mcu = self.jpeg.mcu_list[id_mcu]
            for id_channel in self.jpeg.order:
                n = self.jpeg.dict_channels[id_channel]['number'] #Число блоков канала в 1 MCU
                dc_dht = (0x00 + self.jpeg.dict_channels[id_channel]['dc_dht']).to_bytes(1, 'big') # Так как в таблицу dht ключи байтовые
                ac_dht = (0x10 + self.jpeg.dict_channels[id_channel]['ac_dht']).to_bytes(1, 'big')
                for number_block in range(n):
                    dc_prev = mcu[block][0] - dc[id_channel]
                    self.encode_dc(dc_prev, dc_dht)
                    dc[id_channel] = mcu[block][0]
                    self.encode_ac(mcu[block], ac_dht)
                    block += 1
            if self.jpeg.rst != 0 and id_mcu != 0 and id_mcu % self.jpeg.rst == 0:
                self.flush()
                self.file.write(b'\xFF')
                marker = 0xD0+rst_marker % 8
                self.file.write(bytes([marker]))
                dc = {i: 0 for i in self.jpeg.order}
                rst_marker += 1
        self.flush()
        self.file.write(b'\xFF\xD9')
def nod(data):
    a = data[0]
    for i in range(len(data)-1):
        b = data[i+1]
        while b:
            a, b = b, a % b
    return a

def decode_dc(reader, id_dht):
    if not isinstance(reader, reader_baseline):
        raise TypeError('На вход decode введен не reader')
    size = reader.decode_huffman(id_dht)
    if size == 0:
        return 0
    bits = reader.get_bits(size)
    dc_diff = extend(bits,size)
    return dc_diff
def decode_ac(reader, id_dht):
    if not isinstance(reader, reader_baseline):
        raise TypeError('На вход decode введен не reader')
    i = 1
    block = []
    while i < 64:
        RS = reader.decode_huffman(id_dht)
        if RS == 0x00: 
            block.extend([0]*(64-i))
            break
        elif RS == 0xF0:
            block.extend([0]*16)
            i += 16
            continue
        zero_count = RS >> 4
        block.extend([0]*zero_count)
        i += zero_count
        size = RS & 0x0F
        value = extend(reader.get_bits(size), size)
        block.append(value)
        i += 1
        if i > 64:
            raise ValueError('Переполнение блока AC коэффициентами')
    return block

def extend(value, size):
    if value < (1 << (size - 1)):
        return value - ((1 << size) - 1)
    return value

def encode_extend(value):
    size = abs(value).bit_length()
    if value < 0:
        return size, ((1 << size)-1)-abs(value)
    return size, value

def byte_encode(byte):
    if not(0 <= byte <= 255):
        raise ValueError('На вход byte_encode введен не 1 байт')
    bit_list = []
    for i in range(7,-1,-1):
        bit_list.append((byte >> i) & 1)
    return bit_list

def write_key(path, used_coeffs, repeats, total_needed):
    with open(path, 'w') as f:
        f.write(str(repeats) + '\n')
        for coeff in used_coeffs:
            f.write(f'{coeff[0]} {coeff[1]} {coeff[2]} {coeff[3]}\n')

def write_watermark(path_jpg, path_watermark, path_key, out, strength=3, repeats=5,start_dqt = 1, end_dqt = 30, start_ac = 5, end_ac = 20):
    jpeg = jpeg_baseline(path=path_jpg)
    jpeg_parent = jpg(path_jpg)
    jpeg_parent.analyze()
    if jpeg_parent.baseline != b'':
        jpeg = jpeg_baseline(jpeg_parent)
    elif jpeg_parent.progressive != b'':
        jpeg = jpeg_progressive(jpeg_parent)
    else:
        raise TypeError('Такой тип jprg не поддерживается')
    jpeg.analyze()
    jpeg.parse()
    jpeg.build_matrix()
    jpeg.mcu_analyze(start_dqt,end_dqt,start_ac,end_ac)

    with open(path_watermark, 'rb') as f:
        data = f.read()

    used_coeffs, repeats, total = jpeg.watermark(data, strength=strength, repeats=repeats)
    write_key(path_key, used_coeffs, repeats, total)

    with open(out, 'wb') as file:
        file.write(jpeg.data[:jpeg.end_of_sos])
        writer = writer_baseline(jpeg, file)
        writer.encode_mcu()

def decode_watermark(path_jpg, path_key, path_out):
    jpeg_parent = jpg(path_jpg)
    jpeg_parent.analyze()
    if jpeg_parent.baseline != b'':
        jpeg = jpeg_baseline(jpeg_parent)
    elif jpeg_parent.progressive != b'':
        jpeg = jpeg_progressive(jpeg_parent)
    else:
        raise TypeError('Такой тип jprg не поддерживается')
    jpeg.parse()
    jpeg.build_matrix()
    jpeg.mcu_analyze()

    bits = 0
    bit_count = 0
    with open(path_key, 'r') as f:
        repeats = int(f.readline())
        cur_vals = []
        orig_vals = []
        for line in f:
            line = line.strip()
            if not line:
                continue
            parts = line.split()
            if len(parts) < 4:
                break
            id_mcu, id_block, id_ac, orig_ac = map(int, parts[:4])
            current_ac = jpeg.mcu_list[id_mcu][id_block][id_ac]
            cur_vals.append(current_ac)
            orig_vals.append(orig_ac)

            if len(cur_vals) == repeats:
                positives = sum(1 if c > o else 0 for c, o in zip(cur_vals, orig_vals))
                bit = 1 if positives > repeats // 2 else 0
                bits = (bits << 1) | bit
                bit_count += 1
                cur_vals.clear()
                orig_vals.clear()
    if cur_vals:
        raise ValueError('Количество записей в ключе не кратно числу повторений')

    if bit_count % 8 != 0:
        raise ValueError(f'Получено {bit_count} бит, не кратно 8')

    with open(path_out, 'wb') as out:
        for i in range(bit_count // 8):
            byte = (bits >> (bit_count - 8)) & 0xFF
            out.write(byte.to_bytes(1, 'big'))
            bit_count -= 8

class jpeg_progressive(jpg):
    def __init__(self, parent: jpg = None, path = None):
        raise TypeError('Тип озуп-progressive не поддерживается(может когда-нибудь исправлю, после сессии)')
        if path is not None:
            super().__init__(path)
        elif parent is not None:
            self.__dict__.update(parent.__dict__)
        self.Ss = 0
        self.Se = 0
        self.Ah = 0
        self.Al = 0
    def parse(self):
        super().parse()
        self.parse_sof2()
        self.parse_sos()
    def parse_sof2(self):
        if self.progressive == b'':
            raise ValueError('Не встретился progressive')
        height = int.from_bytes(self.progressive[3:5],'big')
        width = int.from_bytes(self.progressive[5:7],'big')
        self.number_of_channels = self.progressive[7]
        max_h = 0
        max_v = 0
        for i in range(self.number_of_channels):
            h = (self.progressive[9+i*3] & 0xF0) >> 4
            v = self.progressive[9+i*3] & 0x0F
            self.dict_channels[self.progressive[8+i*3]] = \
            {
                'h': h,
                'v': v,
                'number': h*v,
                'dqt': self.progressive[10+i*3]
            }
            max_h = max(h,max_h)
            max_v = max(v,max_v)
        mcu_height = max_v*8
        mcu_width = max_h*8
        self.number_mcu = math.ceil(height/mcu_height)*math.ceil(width/mcu_width)
    def parse_sos(self):
        number = self.sos[2]
        for i in range(number):
            id = self.sos[3+2*i]
            dc_dht = (self.sos[4+2*i] & 0xF0) >> 4
            ac_dht = (self.sos[4+2*i] & 0x0F)
            current = 4+2*i+1
            self.order.append(id)
            self.dict_channels[id].update({'dc_dht': dc_dht, 'ac_dht': ac_dht})
        n = nod([self.dict_channels[i]['number'] for i in self.dict_channels.keys()])
        for i in self.dict_channels.keys():
            self.dict_channels[i]['number'] //= n
        self.Ss = self.sos[current]
        self.Se = self.sos[current + 1]
        byte = self.sos[current+2]
        self.Ah = (byte >> 4) & 0x0F
        self.Al = byte & 0x0F
    def build_matrix(self):
        reader = reader_baseline(self)
        while not self.eof:
            mcu = mcu_baseline(self)    
            if reader.restart:
                mcu.restart()
                reader.restart = False
                print('1')
            mcu.add(reader)


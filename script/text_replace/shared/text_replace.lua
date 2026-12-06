-- テキスト置き換えの共通の処理
--
-- 「テキスト置き換え.anm2」と「テキスト置き換え（入れ子テキスト）.anm2」の本文。
-- 2つのフィルタで同じ処理を別々に書くと、片方だけ直す事故が起きるので、ここに1つだけ書く。
-- tools/embed-shared.py が、各 .anm2 の印の行より下に、このファイルをそのまま写す。
--
-- require で読む形にはしない。AviUtl2 の Lua は package.path を Shift_JIS で持つので、
-- Script フォルダのパスに Shift_JIS で書けない文字があると、モジュールが見つからないため。
--
-- テキストオブジェクトに付けるフィルタ効果。本文の中の「置き換える文字列」を「画像」に置き換えて、描き直す。
--
-- フィルタ効果は描き終わった絵しか受け取れないので、それぞれが元の本文から描き直すと、最後のフィルタの
-- 置き換えしか残らない。そのため、先頭のテキスト置き換えが、同じオブジェクトに付いたテキスト置き換えを
-- すべて読み、1回で描く。2個目以降は何もしない。
-- テキスト置き換えかどうかは、隠した項目「種類」で見分ける（利用者がファイル名を変えても動く）。
-- 入れ子テキストのフィルタも同じ「種類」なので、2種類を混ぜて付けても、先頭の1つがまとめて描く。
--
-- 入れ子テキストは、置き換えた画像の上に重ねて描く（行の幅には数えない）。
-- 「配置位置」は、画像と入れ子テキストの両方でそろえる点を決める（左寄せ[上]なら左上、中央揃え[中]なら中心、
-- 右寄せ[下]なら右下）。入れ子テキストのその点を、画像のその点から (X, Y) ずらした所に合わせる。
-- 入れ子テキストのサイズと X・Y は、画像の元の画素を単位とする。画像を描く倍率と入れ子の拡大率を掛けるので、
-- 本文のサイズや拡大率を変えても、画像と入れ子テキストの位置関係は崩れない。
--
-- 置き換えた画像の前後にも、本文の「字間」を空ける（文字と文字の間と同じ扱い）。
--
-- 本文の中で、2つの置き換え文字列が同じ文字を取り合ったら、案内を出して描き直さない（優先の規則は作らない）。
-- 案内は、選択中だけ描く。それ以外のときは、元の絵のまま何もしない。
--
-- 対応しないもの：本文と入れ子テキストの中のスクリプト（<?…?>）と制御文字、文字毎に個別オブジェクト、
-- 表示速度、縦書き。

local REPLACE_KIND = "テキスト置き換え"
local REPLACE_KIND_ITEM = "種類"
local TEXT_EFFECT = "テキスト"
-- 上下に調べるフィルタ効果の数。1つのオブジェクトに付ける数として十分に大きくする。
local MAX_EFFECTS = 100

-- 「テキスト」と同じ既定値（実機で、新しく置いたテキストの値を読んで確かめた）。
local DEFAULT_FONT_SIZE = 40
local DEFAULT_ALIGNMENT = "左寄せ[上]"

-- 「テキスト」と入れ子テキストの「文字装飾」と、obj.setfont() の装飾の番号。
local DECORATION_NUMBERS = {
	["標準文字"] = 0,
	["影付き文字"] = 1,
	["影付き文字(薄)"] = 2,
	["縁取り文字"] = 3,
	["縁取り文字(細)"] = 4,
	["縁取り文字(太)"] = 5,
	["縁取り文字(角)"] = 6,
}

-- 「テキスト」の「文字揃え」と、入れ子テキストの「配置位置」の横書きの選択肢。
-- horizontal は行をそろえる向き、vertical は基準点の上下。
-- 縦書き（「縦書 上寄[右]」など）は対応しない。
local ALIGNMENTS = {
	["左寄せ[上]"] = { horizontal = "left", vertical = "top" },
	["中央揃え[上]"] = { horizontal = "center", vertical = "top" },
	["右寄せ[上]"] = { horizontal = "right", vertical = "top" },
	["左寄せ[中]"] = { horizontal = "left", vertical = "middle" },
	["中央揃え[中]"] = { horizontal = "center", vertical = "middle" },
	["右寄せ[中]"] = { horizontal = "right", vertical = "middle" },
	["左寄せ[下]"] = { horizontal = "left", vertical = "bottom" },
	["中央揃え[下]"] = { horizontal = "center", vertical = "bottom" },
	["右寄せ[下]"] = { horizontal = "right", vertical = "bottom" },
}

local GUIDE_TITLE = "[テキスト置き換え]"
local GUIDE_FONT = "Yu Gothic UI"
local GUIDE_FONT_SIZE = 24
local GUIDE_DECORATION_EDGE = 3
local GUIDE_TEXT_COLOR = 0xffffff
local GUIDE_EDGE_COLOR = 0x000000

-- obj.getvalue() は、対象が無いとき値を返さない（nil も返さない）。いったん変数に受けて nil にそろえる。
local function read_item(effect_key, item_name)
	local value = obj.getvalue(effect_key, item_name)
	return value
end

local function read_text(effect_key, item_name)
	local value = read_item(effect_key, item_name)
	if value == nil then
		return ""
	end
	return tostring(value)
end

-- obj.getvalue() で読んだ本文は、保存するときの書き方のまま（改行は「\n」、「\」は「\\」）なので、元に戻す。
-- 入れ子テキストの「テキスト」（--text@ の項目）も、同じ書き方で返る（実機で確認）。
local function unescape_text(text)
	local characters = {}
	local position = 1
	while position <= #text do
		local character = string.sub(text, position, position)
		local next_character = string.sub(text, position + 1, position + 1)
		if character == "\\" and next_character == "n" then
			characters[#characters + 1] = "\n"
			position = position + 2
		elseif character == "\\" and next_character == "\\" then
			characters[#characters + 1] = "\\"
			position = position + 2
		else
			characters[#characters + 1] = character
			position = position + 1
		end
	end
	return table.concat(characters)
end

local function split_lines(text)
	local lines = {}
	for line in string.gmatch(text .. "\n", "(.-)\n") do
		lines[#lines + 1] = line
	end
	return lines
end

-- このオブジェクトに付いたテキスト置き換えを、上から順に集める。
-- 戻り値: { effect_key = "効果名:n", position = 自分からの相対位置 } の配列
local function find_replace_effects()
	local replace_effects = {}
	-- 同じ効果名の、何番目のインスタンスか（obj.getvalue の ":n" に使う）。
	local instance_count_by_name = {}
	for position = -MAX_EFFECTS, MAX_EFFECTS do
		-- 無効にしたフィルタ効果は飛ばす（obj.getvalue も無効な効果を数えないため、番号がそろう）。
		local effect_name = obj.getoption("script_name", position, true)
		if effect_name ~= nil and effect_name ~= "" then
			local instance_number = instance_count_by_name[effect_name] or 0
			instance_count_by_name[effect_name] = instance_number + 1
			local effect_key = effect_name .. ":" .. instance_number
			if read_text(effect_key, REPLACE_KIND_ITEM) == REPLACE_KIND then
				replace_effects[#replace_effects + 1] = { effect_key = effect_key, position = position }
			end
		end
	end
	return replace_effects
end

-- 自分より上に、自分と同じファイル名の効果があるか。
local function has_same_script_above()
	local own_name = obj.getoption("script_name")
	for position = -1, -MAX_EFFECTS, -1 do
		if obj.getoption("script_name", position, true) == own_name then
			return true
		end
	end
	return false
end

-- 文字の設定を読む。「テキスト」と入れ子テキストは、項目の名前と値の書き方が同じなので、どちらにも使う。
local function read_font(effect_key)
	return {
		name = read_text(effect_key, "フォント"),
		size = tonumber(read_item(effect_key, "サイズ")) or DEFAULT_FONT_SIZE,
		decoration = DECORATION_NUMBERS[read_text(effect_key, "文字装飾")] or 0,
		text_color = tonumber(read_text(effect_key, "文字色"), 16) or 0xffffff,
		edge_color = tonumber(read_text(effect_key, "影・縁色"), 16) or 0x000000,
		bold = read_text(effect_key, "B") == "1",
		italic = read_text(effect_key, "I") == "1",
		char_spacing = tonumber(read_item(effect_key, "字間")) or 0,
		line_spacing = tonumber(read_item(effect_key, "行間")) or 0,
	}
end

local function set_font(font)
	obj.setfont(
		font.name,
		font.size,
		font.decoration,
		font.text_color,
		font.edge_color,
		font.bold,
		font.italic,
		font.char_spacing,
		font.line_spacing
	)
end

-- 入れ子テキストの設定を読む。「テキスト」の項目が無い（「テキスト置き換え」のフィルタ）か空なら nil。
local function read_nested(effect_key)
	local escaped_text = read_text(effect_key, "テキスト")
	if escaped_text == "" then
		return nil
	end
	return {
		lines = split_lines(unescape_text(escaped_text)),
		font = read_font(effect_key),
		alignment = ALIGNMENTS[read_text(effect_key, "配置位置")] or ALIGNMENTS[DEFAULT_ALIGNMENT],
		x = tonumber(read_item(effect_key, "X")) or 0,
		y = tonumber(read_item(effect_key, "Y")) or 0,
		zoom = (tonumber(read_item(effect_key, "拡大率")) or 100) / 100,
	}
end

-- 置き換え1つ分の設定を読む。置き換える文字列か画像が空なら、まだ設定中とみなして nil を返す。
local function read_replacement(effect_key)
	local target = read_text(effect_key, "置き換える文字列")
	local image_path = read_text(effect_key, "画像")
	if target == "" or image_path == "" then
		return nil
	end
	return {
		target = target,
		image_path = image_path,
		fit_font_height = read_text(effect_key, "画像の大きさ") ~= "元の大きさ",
		nested = read_nested(effect_key),
	}
end

-- 1行の中で、置き換える文字列が出てくる場所をすべて探す。
-- 戻り値: { first = 先頭のバイト位置, last = 末尾のバイト位置, replacement = 置き換え } の配列（first の順）
local function find_matches(line, replacements)
	local matches = {}
	for _, replacement in ipairs(replacements) do
		local search_from = 1
		while true do
			-- 自分自身との重なり（「ああ」に対する「あああ」など）も見つけるため、1バイトずつ進めて探す。
			-- UTF-8 は文字の途中から一致しないので、1バイトずつ進めても、文字の途中に当たることはない。
			local first, last = string.find(line, replacement.target, search_from, true)
			if first == nil then
				break
			end
			matches[#matches + 1] = { first = first, last = last, replacement = replacement }
			search_from = first + 1
		end
	end
	table.sort(matches, function(a, b)
		if a.first == b.first then
			return a.last < b.last
		end
		return a.first < b.first
	end)
	return matches
end

-- 重なった2つの一致があれば、その2つを返す。
local function find_overlap(matches)
	for index = 2, #matches do
		local previous = matches[index - 1]
		local current = matches[index]
		if current.first <= previous.last then
			return previous, current
		end
	end
	return nil
end

-- 1行を、文字と画像の部品に分ける。
-- 戻り値: { kind = "text", text = 文字 } と { kind = "image", replacement = 置き換え } の配列
local function split_line(line, matches)
	local parts = {}
	local text_from = 1
	for _, match in ipairs(matches) do
		if match.first > text_from then
			parts[#parts + 1] = { kind = "text", text = string.sub(line, text_from, match.first - 1) }
		end
		parts[#parts + 1] = { kind = "image", replacement = match.replacement }
		text_from = match.last + 1
	end
	if text_from <= #line then
		parts[#parts + 1] = { kind = "text", text = string.sub(line, text_from) }
	end
	return parts
end

-- 1行の高さと、行の送り（行間を含む）を、文字を描いたときの大きさから測る。
local function measure_line_metrics(font)
	set_font(font)
	local _, line_height = obj.load("text.layout", "あ")
	local _, two_lines_height = obj.load("text.layout", "あ\nあ")
	return line_height, two_lines_height - line_height
end

-- 画像を読み込み、描く大きさを決める。読めないときは nil。
local function measure_image(replacement, font_size)
	if not obj.load("image", replacement.image_path) then
		return nil
	end
	local zoom = 1
	if replacement.fit_font_height and obj.h > 0 then
		zoom = font_size / obj.h
	end
	return { width = obj.w * zoom, height = obj.h * zoom, zoom = zoom }
end

-- 入れ子テキストの大きさを測る。scale（画像を描く倍率 × 入れ子の拡大率）を掛けた大きさにする。
local function measure_nested(nested, scale)
	local line_height, line_pitch = measure_line_metrics(nested.font)
	local line_widths = {}
	local width = 0
	for line_index, line in ipairs(nested.lines) do
		local line_width = 0
		if line ~= "" then
			set_font(nested.font)
			line_width = obj.load("text.layout", line)
		end
		line_widths[line_index] = line_width * scale
		width = math.max(width, line_widths[line_index])
	end
	return {
		width = width,
		height = (line_height + line_pitch * (#nested.lines - 1)) * scale,
		line_widths = line_widths,
		line_height = line_height * scale,
		line_pitch = line_pitch * scale,
		scale = scale,
	}
end

-- 文字と文字の間に空く「字間」の量を、文字を描いたときの幅から測る（字間の単位を推測しないため）。
local function measure_char_gap(font)
	set_font(font)
	local one_width = obj.load("text.layout", "あ")
	local two_width = obj.load("text.layout", "ああ")
	return two_width - one_width * 2
end

-- 行ごとに、部品の大きさと行の幅を測る。
-- 戻り値: { parts = 部品（width・height・gap_before を足したもの）, width = 行の幅 } の配列。
-- 画像が読めないときは nil と、その画像。
-- gap_before は、前の部品との間に空ける字間（行の先頭の部品は 0）。
local function measure_lines(lines_parts, font)
	local char_gap = measure_char_gap(font)
	local image_sizes = {}
	local measured_lines = {}
	for _, parts in ipairs(lines_parts) do
		local line_width = 0
		for part_index, part in ipairs(parts) do
			if part_index == 1 then
				part.gap_before = 0
			else
				part.gap_before = char_gap
			end
			if part.kind == "text" then
				set_font(font)
				part.width, part.height = obj.load("text.layout", part.text)
			else
				local replacement = part.replacement
				local path = replacement.image_path
				local key = path .. (replacement.fit_font_height and ":fit" or ":original")
				if image_sizes[key] == nil then
					image_sizes[key] = measure_image(replacement, font.size)
					if image_sizes[key] == nil then
						return nil, path
					end
				end
				part.size = image_sizes[key]
				part.width = part.size.width
				part.height = part.size.height
				-- 入れ子テキストは、置き換えごとに1回だけ測る（同じ置き換えは、何回出てきても同じ画像・同じ倍率）。
				if replacement.nested ~= nil and replacement.nested_size == nil then
					local scale = part.size.zoom * replacement.nested.zoom
					replacement.nested_size = measure_nested(replacement.nested, scale)
				end
			end
			line_width = line_width + part.gap_before + part.width
		end
		measured_lines[#measured_lines + 1] = { parts = parts, width = line_width }
	end
	return measured_lines, nil
end

-- 基準点から、配置の向きに応じて、箱の始まり（左端か上端）までずらす量。
local function anchor_offset(direction, size)
	if direction == "left" or direction == "top" then
		return 0
	elseif direction == "right" or direction == "bottom" then
		return size
	end
	return size / 2
end

-- 入れ子テキストの箱の位置を決める。
-- 画像の、配置位置の点（左上・中心・右下など）から (X, Y) ずらした所が、入れ子テキストの同じ点になる。
-- X・Y は画像の元の画素が単位なので、入れ子テキストと同じ倍率（size.scale）を掛ける。
-- 戻り値: { left, top, nested, size }（座標は draw_lines の中の座標）
local function place_nested(image_left, image_top, image_width, image_height, nested, size)
	local anchor_x = image_left + anchor_offset(nested.alignment.horizontal, image_width) + nested.x * size.scale
	local anchor_y = image_top + anchor_offset(nested.alignment.vertical, image_height) + nested.y * size.scale
	return {
		left = anchor_x - anchor_offset(nested.alignment.horizontal, size.width),
		top = anchor_y - anchor_offset(nested.alignment.vertical, size.height),
		nested = nested,
		size = size,
	}
end

-- 入れ子テキストを、行ごとに配置位置の向きでそろえて描く。
-- offset_x・offset_y は、draw_lines の中の座標から仮想バッファの座標へ移す量。
local function draw_nested(box, offset_x, offset_y)
	local nested = box.nested
	local size = box.size
	for line_index, line in ipairs(nested.lines) do
		if line ~= "" then
			local line_width = size.line_widths[line_index]
			local line_left = box.left + anchor_offset(nested.alignment.horizontal, size.width - line_width)
			local center_x = line_left + line_width / 2
			local center_y = box.top + (line_index - 1) * size.line_pitch + size.line_height / 2
			set_font(nested.font)
			obj.load("text", line)
			obj.draw(offset_x + center_x, offset_y + center_y, 0, size.scale)
		end
	end
end

-- 部品を仮想バッファに並べて描き、オブジェクトの絵にする。
--
-- 位置は、まず「広げる前の仮想バッファ」の座標で決める。
-- 横は、行の中でいちばん広い幅（base_width）の仮想バッファの中心を 0 とする。
-- 縦は、文字の部分（text_block）の上端を 0 とする。
-- その後、背の高い画像や入れ子テキストがはみ出した分だけ、仮想バッファを上下左右に広げる。
-- はみ出しが無いときは、広げる前と同じ絵になる。
local function draw_lines(measured_lines, font, alignment)
	local line_height, line_pitch = measure_line_metrics(font)

	-- 文字の行の位置は「テキスト」と同じに保つ（行の送りは変えない）。
	local text_block_height = line_height + line_pitch * (#measured_lines - 1)
	local function line_center_y(line_index)
		return (line_index - 1) * line_pitch + line_height / 2
	end

	local base_width = 1
	for _, line in ipairs(measured_lines) do
		base_width = math.max(base_width, math.ceil(line.width))
	end

	-- 部品の位置（左端と上下中央）を決める。
	for line_index, line in ipairs(measured_lines) do
		local left = -base_width / 2
		if alignment.horizontal == "center" then
			left = -line.width / 2
		elseif alignment.horizontal == "right" then
			left = base_width / 2 - line.width
		end
		local x = left
		for _, part in ipairs(line.parts) do
			x = x + part.gap_before
			part.left = x
			part.center_y = line_center_y(line_index)
			x = x + part.width
		end
	end

	-- 描く物の範囲を調べる。入れ子テキストの箱も、ここで決める。
	local content_left = -base_width / 2
	local content_right = base_width / 2
	local content_top = 0
	local content_bottom = text_block_height
	local nested_boxes = {}
	for _, line in ipairs(measured_lines) do
		for _, part in ipairs(line.parts) do
			local part_top = part.center_y - part.height / 2
			content_top = math.min(content_top, part_top)
			content_bottom = math.max(content_bottom, part_top + part.height)
			if part.kind == "image" and part.replacement.nested ~= nil then
				local box = place_nested(
					part.left,
					part_top,
					part.width,
					part.height,
					part.replacement.nested,
					part.replacement.nested_size
				)
				nested_boxes[#nested_boxes + 1] = box
				content_left = math.min(content_left, box.left)
				content_right = math.max(content_right, box.left + box.size.width)
				content_top = math.min(content_top, box.top)
				content_bottom = math.max(content_bottom, box.top + box.size.height)
			end
		end
	end
	local extra_left = math.ceil(-base_width / 2 - content_left)
	local extra_right = math.ceil(content_right - base_width / 2)
	local extra_top = math.ceil(-content_top)
	local extra_bottom = math.ceil(content_bottom - text_block_height)

	local canvas_width = base_width + extra_left + extra_right
	local canvas_height = math.max(1, math.ceil(text_block_height) + extra_top + extra_bottom)
	-- 広げた仮想バッファ（中心が原点）の中での、広げる前の仮想バッファの中心（横）と、文字の部分の上端（縦）。
	local offset_x = -canvas_width / 2 + extra_left + base_width / 2
	local text_block_top = -canvas_height / 2 + extra_top

	obj.setoption("drawtarget", "tempbuffer", canvas_width, canvas_height)
	for _, line in ipairs(measured_lines) do
		for _, part in ipairs(line.parts) do
			local center_x = offset_x + part.left + part.width / 2
			local center_y = text_block_top + part.center_y
			if part.kind == "text" then
				set_font(font)
				obj.load("text", part.text)
				obj.draw(center_x, center_y, 0, 1)
			else
				obj.load("image", part.replacement.image_path)
				obj.draw(center_x, center_y, 0, part.size.zoom)
			end
		end
	end
	-- 入れ子テキストは、すべての行と画像の上に重ねる。
	for _, box in ipairs(nested_boxes) do
		draw_nested(box, offset_x, text_block_top)
	end
	obj.load("tempbuffer")

	-- 文字揃えの基準点に合わせる（「テキスト」と同じく、左寄せ[上]なら左上が基準）。
	-- 基準は、広げた仮想バッファではなく、広げる前の仮想バッファと文字の部分にする。
	-- 背の高い画像や入れ子テキストを置いても、文字の行の位置が動かないようにするため。
	if alignment.horizontal == "left" then
		obj.cx = offset_x - base_width / 2
	elseif alignment.horizontal == "right" then
		obj.cx = offset_x + base_width / 2
	else
		obj.cx = offset_x
	end
	if alignment.vertical == "top" then
		obj.cy = text_block_top
	elseif alignment.vertical == "bottom" then
		obj.cy = text_block_top + text_block_height
	else
		obj.cy = text_block_top + text_block_height / 2
	end
end

local function show_guide(guide_line)
	-- 選択中だけ案内を描く。obj.getoption("gui") は、オブジェクトを選択してプレビューしているときだけ true。
	-- それ以外のときは、元の絵のまま何もしない。
	if obj.getoption("gui") ~= true then
		return
	end
	obj.setfont(GUIDE_FONT, GUIDE_FONT_SIZE, GUIDE_DECORATION_EDGE, GUIDE_TEXT_COLOR, GUIDE_EDGE_COLOR)
	obj.load("text", GUIDE_TITLE .. "\n" .. guide_line)
	obj.cx = 0
	obj.cy = 0
end

local function replace_text()
	-- 先頭のテキスト置き換えだけが描く。
	-- 1つのオブジェクトに多く付けたとき、2個目以降がすべての効果を調べると重いので、先に上だけを見る。
	-- 上に同じファイル名の効果があれば、同じ種類なので、自分は先頭ではない。
	-- 2種類のファイルを混ぜたときは、ここを通り抜けても、次の調べで先頭かどうかが分かる。
	if has_same_script_above() then
		return
	end
	local replace_effects = find_replace_effects()
	if #replace_effects == 0 or replace_effects[1].position ~= 0 then
		return
	end

	local escaped_text = read_item(TEXT_EFFECT, "テキスト")
	if escaped_text == nil then
		show_guide("テキストオブジェクトに付けてください。")
		return
	end

	local alignment = ALIGNMENTS[read_text(TEXT_EFFECT, "文字揃え")]
	if alignment == nil then
		show_guide("縦書きには対応していません。")
		return
	end

	local replacements = {}
	for _, replace_effect in ipairs(replace_effects) do
		local replacement = read_replacement(replace_effect.effect_key)
		if replacement ~= nil then
			replacements[#replacements + 1] = replacement
		end
	end
	if #replacements == 0 then
		-- まだ設定中。元の絵のまま。
		return
	end

	local lines = split_lines(unescape_text(tostring(escaped_text)))
	local lines_parts = {}
	local has_image = false
	for _, line in ipairs(lines) do
		local matches = find_matches(line, replacements)
		local first, second = find_overlap(matches)
		if first ~= nil then
			local overlapped_text =
				string.sub(line, math.min(first.first, second.first), math.max(first.last, second.last))
			show_guide(
				"「"
					.. first.replacement.target
					.. "」と「"
					.. second.replacement.target
					.. "」が、本文の「"
					.. overlapped_text
					.. "」で重なっています。"
			)
			return
		end
		if #matches > 0 then
			has_image = true
		end
		lines_parts[#lines_parts + 1] = split_line(line, matches)
	end
	if not has_image then
		-- 置き換える文字列が本文に無い。元の絵のまま。
		return
	end

	-- 画像を測るために読み込むと、元の絵が置き換わる。画像が読めなかったときに元の絵へ戻せるよう、先に取っておく。
	local original_cx, original_cy = obj.cx, obj.cy
	obj.copybuffer("tempbuffer", "object")

	local font = read_font(TEXT_EFFECT)
	local measured_lines, missing_image = measure_lines(lines_parts, font)
	if measured_lines == nil then
		obj.copybuffer("object", "tempbuffer")
		obj.cx, obj.cy = original_cx, original_cy
		-- 案内には、ファイル名だけを出す（フォルダまで出すと長く、利用者の名前などが画面に映る）。
		local file_name = string.match(missing_image, "[^\\/]+$") or missing_image
		show_guide("画像を読み込めません：" .. file_name)
		return
	end
	draw_lines(measured_lines, font, alignment)
end

replace_text()

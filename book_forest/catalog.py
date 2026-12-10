"""Small, curated botanical collection and persistent random assignment."""

from __future__ import annotations

from dataclasses import dataclass
import random
from urllib.parse import quote


@dataclass(frozen=True)
class Plant:
    id: str
    name: str
    scientific: str
    form: str
    description: str
    color: str

    @property
    def source_url(self) -> str:
        return "https://powo.science.kew.org/results?q=" + quote(self.scientific)


# Descriptions are original short visual introductions, not copied database text.
# Scientific names are lookup keys; individual identifications can be reviewed in POWO.
_ROWS = [
    ("ginkgo", "银杏", "Ginkgo biloba", "tree", "扇形叶片容易辨认，秋季常变成明亮的黄色。", "#d7b851"),
    ("red-maple", "鸡爪槭", "Acer palmatum", "tree", "叶片分裂如手掌，枝叶在不同季节呈现丰富颜色。", "#d76b55"),
    ("osmanthus", "桂花", "Osmanthus fragrans", "tree", "常绿的小树，开花时有浓郁而细腻的香气。", "#e9c46b"),
    ("cherry", "山樱花", "Prunus serrulata", "tree", "春季开出成簇的花，花后再渐渐铺开叶片。", "#e6a3b4"),
    ("willow", "垂柳", "Salix babylonica", "tree", "枝条柔软下垂，靠近水岸时尤其醒目。", "#9dc07b"),
    ("dawn-redwood", "水杉", "Metasequoia glyptostroboides", "tree", "树形挺拔，羽状的小叶随季节改变颜色。", "#a98e58"),
    ("camphor", "樟", "Cinnamomum camphora", "tree", "枝叶繁密的常绿树，能形成宽阔的树荫。", "#83ab77"),
    ("magnolia", "玉兰", "Magnolia denudata", "tree", "大朵花常在早春先于新叶开放。", "#e9d8d4"),
    ("pine", "油松", "Pinus tabuliformis", "tree", "常绿针叶和粗糙的树干勾出清晰轮廓。", "#769a73"),
    ("cedar", "雪松", "Cedrus deodara", "tree", "层叠枝条组成舒展的塔形树冠。", "#81a695"),
    ("birch", "白桦", "Betula platyphylla", "tree", "浅色树皮与轻盈叶冠是它鲜明的特征。", "#c4c8aa"),
    ("oak", "栓皮栎", "Quercus variabilis", "tree", "叶缘有锯齿，坚实的枝干能撑起宽阔树冠。", "#9c9b65"),
    ("banyan", "榕树", "Ficus microcarpa", "tree", "树冠舒展，有时会形成向下伸展的气根。", "#669374"),
    ("jacaranda", "蓝花楹", "Jacaranda mimosifolia", "tree", "细碎叶片之间开出成片的蓝紫色花。", "#9b90bf"),
    ("linden", "椴树", "Tilia cordata", "tree", "心形叶片形成柔和树冠，花序旁有独特苞片。", "#a9b979"),
    ("sweetgum", "枫香", "Liquidambar formosana", "tree", "掌状叶片在秋季呈现暖红与金黄。", "#cb7954"),
    ("camellia", "山茶", "Camellia japonica", "shrub", "厚实的常绿叶衬着层层展开的花瓣。", "#d9717a"),
    ("azalea", "杜鹃花", "Rhododendron simsii", "shrub", "春季花朵聚在枝端，颜色格外鲜明。", "#d479a2"),
    ("hydrangea", "绣球", "Hydrangea macrophylla", "shrub", "许多小花聚成饱满的花球。", "#8aabd1"),
    ("gardenia", "栀子", "Gardenia jasminoides", "shrub", "白花与深绿叶片相映，花香清晰可辨。", "#eee0bf"),
    ("lilac", "紫丁香", "Syringa oblata", "shrub", "小花汇成花序，在春日呈现柔和的紫色。", "#b59ac4"),
    ("hibiscus", "木槿", "Hibiscus syriacus", "shrub", "夏秋时节不断开出醒目的五瓣花。", "#d9a4b7"),
    ("forsythia", "连翘", "Forsythia suspensa", "shrub", "早春的黄色花朵常先于叶片点亮枝条。", "#edc85d"),
    ("rose", "玫瑰", "Rosa rugosa", "shrub", "带刺枝条、褶皱叶片与芬芳花朵相伴。", "#d87e89"),
    ("lavender", "狭叶薰衣草", "Lavandula angustifolia", "flower", "细长叶片与紫色花穗构成轻盈轮廓。", "#a699cf"),
    ("sunflower", "向日葵", "Helianthus annuus", "flower", "宽大叶片托着明亮的黄色头状花序。", "#efc65c"),
    ("poppy", "虞美人", "Papaver rhoeas", "flower", "薄而轻的花瓣在风里显得格外灵动。", "#da705c"),
    ("iris", "鸢尾", "Iris tectorum", "flower", "剑形叶片之间伸出结构独特的花。", "#8798d2"),
    ("lotus", "莲", "Nelumbo nucifera", "flower", "圆叶浮出水面，花朵在长花梗顶端开放。", "#dfa2ac"),
    ("peony", "芍药", "Paeonia lactiflora", "flower", "层叠花瓣与茂密的叶片让花期格外丰盛。", "#dc8fa6"),
    ("daisy", "雏菊", "Bellis perennis", "flower", "小巧的花序贴近地面，白色舌状花围着黄色中心。", "#ebe5cb"),
    ("cosmos", "秋英", "Cosmos bipinnatus", "flower", "细裂的叶片与轻盈的花朵适合成片生长。", "#dfa0ad"),
    ("jasmine", "茉莉", "Jasminum sambac", "vine", "白色小花具有鲜明香气，枝条可攀援生长。", "#e8d8c3"),
    ("wisteria", "紫藤", "Wisteria sinensis", "vine", "一串串垂下的紫色花序悬在攀援枝条间。", "#a897c2"),
    ("ivy", "常春藤", "Hedera helix", "vine", "常绿藤蔓沿着可依附的表面蔓延。", "#779b78"),
    ("morning-glory", "牵牛", "Ipomoea nil", "vine", "缠绕的茎与漏斗形花朵带着晨间气息。", "#9887c2"),
    ("grape", "葡萄", "Vitis vinifera", "vine", "卷须帮助藤蔓攀附，果实结成下垂的串。", "#9b8ab0"),
    ("bougainvillea", "叶子花", "Bougainvillea spectabilis", "vine", "色彩醒目的苞片围着小小的花。", "#d57c92"),
    ("maidenhair", "铁线蕨", "Adiantum capillus-veneris", "fern", "纤细深色叶柄托起一片片小扇形叶。", "#83ad8d"),
    ("sword-fern", "肾蕨", "Nephrolepis exaltata", "fern", "羽状叶片向外弯展，形成浓密的绿色丛。", "#78a787"),
    ("birdnest", "巢蕨", "Asplenium nidus", "fern", "整片宽叶从中央向四周舒展。", "#83b391"),
    ("bracken", "蕨", "Pteridium aquilinum", "fern", "叶片不断分裂展开，呈现宽大的羽状形态。", "#95aa7b"),
    ("aloe", "库拉索芦荟", "Aloe vera", "succulent", "厚实的叶片从中心呈莲座状向外生长。", "#91b996"),
    ("jade", "玉树", "Crassula ovata", "succulent", "肉质叶片长在分枝上，株形如一棵小树。", "#a6b989"),
    ("echeveria", "静夜", "Echeveria derenbergii", "succulent", "紧密排列的肉质叶片组成小巧莲座。", "#b1c2a7"),
    ("pricklypear", "仙人掌", "Opuntia ficus-indica", "succulent", "扁平茎节一片接一片地向上延伸。", "#9bb77b"),
    ("agave", "龙舌兰", "Agave americana", "succulent", "坚挺的长叶围成具有雕塑感的莲座。", "#a8b8a5"),
    ("haworthia", "十二卷", "Haworthiopsis attenuata", "succulent", "细长肉质叶密集生长，表面有醒目的纹理。", "#91a98f"),
]

PLANTS = tuple(Plant(*row) for row in _ROWS)
BY_ID = {plant.id: plant for plant in PLANTS}
assert len(BY_ID) == len(PLANTS)


def assign_plant(book_id: str, used_ids: set[str] | None = None, seed: int | None = None) -> Plant:
    """Choose from the least-used pool; persisted caller state makes it permanent."""
    rng = random.Random(seed)
    used_ids = used_ids or set()
    pool = [p for p in PLANTS if p.id not in used_ids] or list(PLANTS)
    return rng.choice(pool)

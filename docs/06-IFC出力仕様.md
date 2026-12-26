# 06. IFC 出力仕様

## 1. 方針

| 項目 | 決定 | 理由 |
|---|---|---|
| **既定スキーマ** | **IFC2x3 (TC1)** | BIM図面審査で推奨されているバージョンが IFC2x3 |
| 選択可能 | IFC4 (ADD2) | 将来の BIMデータ審査（2029年春予定）および一般的な BIM 連携向け |
| ファイル形式 | STEP Physical File (`.ifc`) | 標準。IFCXML / IFCZIP は Phase 4 で検討 |
| 長さ単位 | `MILLIMETRE` | Jw_cad 実寸と一致し、丸め誤差が出ない |
| 幾何表現 | **`SweptSolid`（押し出し）中心** | メッシュ化しないことで、部材が「壁」として編集可能な形で相手ソフトに渡る |
| 生成ライブラリ | **IfcOpenShell (Python)** | IFC2x3 / IFC4 双方を書ける実績あるOSS |

> **重要**: 三角メッシュ（`FacetedBrep` / `Tessellation`）で出力すると、
> 受け取ったBIMソフトでは「ただの塊」になり、部材として編集も集計もできない。
> 押し出し表現を維持することが、Jw3D の IFC 出力の価値そのものである。

## 2. 空間階層

```
IfcProject
 └ IfcSite                         ← BM.site
    └ IfcBuilding                  ← BM.building
       ├ IfcBuildingStorey "1F"    ← BM.storeys[]
       │   ├ IfcSpace              ← BM.spaces[]（IfcRelAggregates）
       │   └ 部材                   ← IfcRelContainedInSpatialStructure
       ├ IfcBuildingStorey "2F"
       └ IfcBuildingStorey "RF"
```

関係エンティティ:

| 関係 | 用途 |
|---|---|
| `IfcRelAggregates` | Project–Site–Building–Storey、Storey–Space の分解関係 |
| `IfcRelContainedInSpatialStructure` | 部材を階に所属させる |
| `IfcRelVoidsElement` | 壁 ← 開口 |
| `IfcRelFillsElement` | 開口 ← 建具（Door / Window） |
| `IfcRelSpaceBoundary` | 室 ← 境界部材（Phase 3。法規算定の根拠になる） |
| `IfcRelAssociatesMaterial` | 部材 ← 材料 |
| `IfcRelDefinesByProperties` | 部材 ← プロパティセット |
| `IfcRelConnectsPathElements` | 壁同士の接合（S5.4） |

## 3. 部材マッピング

| BM `kind` | IFC2x3 クラス | PredefinedType | 幾何 |
|---|---|---|---|
| `壁` | `IfcWallStandardCase` | – | `Axis`(Curve2D) + `Body`(SweptSolid) |
| `壁`（非標準形状） | `IfcWall` | – | `Body`(SweptSolid / Clipping) |
| `床` | `IfcSlab` | `FLOOR` | `Body`(SweptSolid) |
| `屋根` | `IfcRoof` + 子 `IfcSlab` | `ROOF` | `Body`(Clipping) |
| `柱` | `IfcColumn` | – | `Body`(SweptSolid) |
| `梁` | `IfcBeam` | – | `Body`(SweptSolid) |
| `開口` | `IfcOpeningElement` | – | `Body`(SweptSolid) |
| `建具_ドア` | `IfcDoor` | – | `Body`(SweptSolid) |
| `建具_窓` | `IfcWindow` | – | `Body`(SweptSolid) |
| `階段` | `IfcStair` + `IfcStairFlight` | – | `Body`(複合) |
| `室` | `IfcSpace` | `INTERNAL` | `Body`(SweptSolid) + `FootPrint` |
| `敷地` | `IfcSite` | – | `FootPrint`(Curve2D) |

**`IfcWallStandardCase` の条件**: 一様な厚さで、+Z 方向に鉛直押し出しされた壁。
Jw3D の壁は S10 の設計上つねにこれを満たすため、既定でこちらを使う。
勾配天井で上端を切った壁だけ `IfcWall` + `IfcBooleanClippingResult` にする。

## 4. 幾何表現の作り方

### 4.1 壁（IfcWallStandardCase）

```
IfcProductDefinitionShape
 ├ IfcShapeRepresentation (Identifier="Axis", Type="Curve2D")
 │    └ IfcPolyline  ← 壁中心線（局所座標）
 └ IfcShapeRepresentation (Identifier="Body", Type="SweptSolid")
      └ IfcExtrudedAreaSolid
           ├ SweptArea      = IfcArbitraryClosedProfileDef(IfcPolyline)  ← 平面プロファイル
           ├ Position       = IfcAxis2Placement3D
           ├ ExtrudedDirection = IfcDirection(0,0,1)
           └ Depth          = h
```

`Axis` 表現を必ず入れる。これがあると受け取り側ソフトが壁を「線として編集」できる。

### 4.2 局所配置（IfcLocalPlacement）

BM はグローバル座標で持つが、IFC では階層的な局所配置を作る。

```
Site.ObjectPlacement     = IfcLocalPlacement(親=なし, 原点=(0,0,0))
Building.ObjectPlacement = IfcLocalPlacement(親=Site,     原点=(0,0,0))
Storey.ObjectPlacement   = IfcLocalPlacement(親=Building, 原点=(0,0,elevation))
Element.ObjectPlacement  = IfcLocalPlacement(親=Storey,   原点=部材のローカル原点)
```

壁の場合、部材のローカル原点は**中心線の始点**、X 軸方向は**中心線の方向**とする。
これにより `Axis` 表現が (0,0)〜(L,0) の単純な直線になり、相手ソフトで扱いやすい。

### 4.3 開口

```
IfcOpeningElement
 ├ ObjectPlacement : ホスト壁のローカル配置を親にする
 └ Body            : IfcExtrudedAreaSolid（幅 × 高さの矩形を、壁厚方向に押し出す）

IfcRelVoidsElement(RelatingBuildingElement=壁, RelatedOpeningElement=開口)
IfcRelFillsElement(RelatingOpeningElement=開口, RelatedBuildingElement=IfcWindow)
```

開口の押し出しは、**壁厚より十分に長く**（両側に 50mm ずつ余裕）作る。
面が一致すると受け取り側で穴が抜けないことがあるため。

## 5. プロパティセット

### 5.1 標準 Pset（IFC 標準）

| 部材 | Pset | 主な項目 |
|---|---|---|
| 壁 | `Pset_WallCommon` | `Reference`, `IsExternal`, `LoadBearing`, `FireRating`, `ThermalTransmittance` |
| 床 | `Pset_SlabCommon` | `Reference`, `IsExternal`, `LoadBearing`, `FireRating` |
| 柱 | `Pset_ColumnCommon` | `Reference`, `LoadBearing`, `FireRating` |
| 梁 | `Pset_BeamCommon` | `Reference`, `LoadBearing`, `FireRating` |
| ドア | `Pset_DoorCommon` | `Reference`, `IsExternal`, `FireRating`, `FireExit` |
| 窓 | `Pset_WindowCommon` | `Reference`, `IsExternal`, `FireRating` |
| 室 | `Pset_SpaceCommon` | `Reference`, `IsExternal`, `GrossPlannedArea`, `NetPlannedArea` |
| 建物 | `Pset_BuildingCommon` | `BuildingID`, `IsPermanentID`, `OccupancyType`, `GrossPlannedArea` |

BM の属性からのマッピング:

| BM | IFC Pset プロパティ |
|---|---|
| `attrs.structural` | `LoadBearing` |
| `attrs.fire` | `FireRating` |
| 外周判定（S7.1 の外周に接する壁） | `IsExternal` |
| `attrs.name` | `Reference` |

### 5.2 数量セット（Qto）

| 部材 | Qto | 項目 |
|---|---|---|
| 壁 | `Qto_WallBaseQuantities` | `Length`, `Height`, `Width`, `GrossFootprintArea`, `NetSideArea`, `GrossVolume`, `NetVolume` |
| 床 | `Qto_SlabBaseQuantities` | `Width`(厚), `GrossArea`, `NetArea`, `GrossVolume` |
| 室 | `Qto_SpaceBaseQuantities` | `Height`, `NetFloorArea`, `GrossFloorArea`, `NetVolume`, `NetPerimeter` |

BM の `quantities` から機械的に書く。**面積表（07章）と同じ値を使う**ことで、
IFC と申請図書の数値が必ず一致する（要件 B: 図面整合）。

### 5.3 カスタム Pset（Jw3D 固有）

トレーサビリティのために、独自 Pset を1つだけ持つ。

`Pset_Jw3D_Provenance`

| プロパティ | 型 | 内容 |
|---|---|---|
| `SourceDrawing` | Text | 元図面ファイル名 |
| `SourceLayer` | Text | 元のレイヤグループ/レイヤ（例 `0/1`） |
| `SourcePenColor` | Integer | 元の線色 |
| `GeoKey` | Text | 幾何ハッシュ |
| `AttributeOrigin` | Text | 属性の出所（`attr_origin` を JSON 文字列で） |
| `IsEstimated` | Boolean | 既定値（DEF）由来の値を含むか |
| `Jw3DVersion` | Text | 生成ツールのバージョン |

> `IsEstimated = TRUE` の部材は「設計者が明示していない値で立っている」ことを意味する。
> 審査側・受け取り側がこれを機械的に抽出できるようにしておくことは、
> ツールとしての誠実さの担保になる。

## 6. 命名・識別

| 項目 | 規則 |
|---|---|
| `GlobalId` | IFC GUID（22文字圧縮形式）。**BM の `id` から決定的に生成**する（UUIDv5 相当）。再変換しても同じ部材は同じ GUID になる |
| `Name` | BM の `attrs.name`。無ければ `<種別>-<連番>` |
| `Description` | 元レイヤ情報（`Jw layer 0/1 pen 2`） |
| `ObjectType` | BM の `attrs.material` |
| `Tag` | BM の `geo_key` |

**GlobalId を決定的にする**のは重要。図面を修正して再変換したとき、
変わっていない部材の GUID が保たれれば、審査側・受け取り側で差分が取れる。

## 7. IFC4 への切り替え

`--schema IFC4` で切り替える。差分は限定的で、次を吸収する。

| 項目 | IFC2x3 | IFC4 |
|---|---|---|
| 壁 | `IfcWallStandardCase` | `IfcWall` + `PredefinedType=SOLIDWALL` |
| スラブ型 | `IfcSlabTypeEnum` | 同左（`PredefinedType` が必須化） |
| 単位・所有履歴 | `IfcOwnerHistory` 必須 | 任意 |
| 空間境界 | `IfcRelSpaceBoundary` | `IfcRelSpaceBoundary1stLevel/2ndLevel` |

実装は**スキーマ差分を1モジュールに閉じ込める**（`jw3d/ifc/schema_adapter.py`）。

## 8. 検証

出力後、必ず次の自己検証を行う（`V-X` 系診断）。

| ID | 検証 |
|---|---|
| V-X01 | すべての部材が階（`IfcRelContainedInSpatialStructure`）に所属している |
| V-X02 | すべての部材が `Body` 表現を持つ |
| V-X03 | 押し出し高さ・厚さが正の値である |
| V-X04 | 開口が `IfcRelVoidsElement` でホストに関連づいている |
| V-X05 | `GlobalId` が重複していない |
| V-X06 | 単位系が `MILLIMETRE` / `SQUARE_METRE` / `CUBIC_METRE` で一貫している |
| V-X07 | `Qto_*` の数量が BM の `quantities` と一致する |
| V-X08 | IfcOpenShell で書いた IFC を**読み直して**、部材数・階層が一致する（ラウンドトリップ） |

さらに **外部ビューアでの目視確認を受け入れ基準に含める**（09章）:
BIMvision / Solibri Anywhere / usBIM.viewer / Blender + BlenderBIM の
少なくとも2種類で階層とプロパティが正しく読めること。

## 9. 参考

- IfcOpenShell https://github.com/opensourcebim/ifcopenshell
- IfcOpenShell Academy「Creating a simple wall with property set and quantity information」 https://academy.ifcopenshell.org/posts/creating-a-simple-wall-with-property-set-and-quantity-information/
- IfcOpenShell docs `Ifc2x3::IfcWallStandardCase` https://ifcopenshell.github.io/docs/rst_files/class_ifc2x3_1_1_ifc_wall_standard_case.html
- BIMライブラリ技術研究組合「BIM図面審査支援ツール／サンプルモデル」 https://blcj.or.jp/archive_index/samplemodel/

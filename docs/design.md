# System design and supply decision

**Keep the 5 Ah battery for design calculations. Defer the purchase decision.** The other two candidates each fail one sizing requirement. Domestic availability, connector revision and installed mass need separate confirmation.

[Aircraft layout](assets/airframe.png) · [Payload interface](assets/interface.png) · [Plate geometry](assets/plate.png) · [24-line bill of materials](../reports/bom.csv)

## Mass ownership

The aircraft has twelve parent entries including the complete RGB pod and a 90 g unallocated reserve. The next twelve lines form the pod subtotal, including its own 40.381 g reserve. Sum rows with `parent=aircraft` for total mass. Summing all rows counts the same pod twice. Each material line has an owner function, mass basis and open specification question.

The 80 × 60 mm plate includes four 3.2 mm holes. The revised 2 mm plate adds two 18 × 26 mm windows with 3 mm corner radii. At 2.7 g/cm³, calculated plate mass falls from 38.62 g to 20.78 g. That saves 17.84 g, or 46.20% of the original plate mass. The pod becomes 162.16 g and the aircraft budget becomes 1,428.16 g.

## Battery decision

| Candidate | Pack | Estimated aircraft | Budget / sizing endurance | Decision |
|---|---:|---:|---:|---|
| GNB33004S100A | 292 g | 1,302.16 g | 10.00 / 8.73 min | Reject at sizing mass |
| GNB45004S110A | 443 g | 1,453.16 g | 11.87 / 11.87 min | Over by 3.16 g. Resolve XT60 vs XT90. |
| GEA504S60E5GT | 418 g | 1,428.16 g | 13.47 / 13.22 min | Design baseline. Confirm EC5 and landed terms. |

[Recomputed comparison](../reports/batteries.csv) · [Original trade study](../evidence/battery_tradeoff.csv) · [Sensitivity cases](../reports/stress.csv)

The sizing point is the larger of 1,450 g and calculated aircraft mass. At 14.8 V the program interpolates the per-motor factory power at one quarter of the sizing load. It applies the configured installation and cruise factors and adds the auxiliary load. Endurance in minutes equals 60 times usable Wh divided by cruise W. The minimum design thrust ratio is 2.0 after 15% derating.

At 1,450 g, 235.09 W and 70% usable energy, the capacity floor is **3.783 Ah rounded up to 1 mAh**. With the remaining BOM fixed, the pack and any incremental hardware have **439.844 g** available. These are search filters. Connector fit, installed mass, supply and bench acceptance remain separate checks.

| Sensitivity | Result | Decision |
|---|---|---|
| Selected pack +20 g | 1.84 g margin | Recheck cable and retention allowances |
| Selected pack +40 g | 18.16 g over budget | Reject this configuration |
| 60% usable energy plus 20% more cruise power | 9.44 min | Keep the endurance risk open |

## Boundaries between builds

The 460 mm quadrotor is a design calculation. The five recorded flights use the PX4 `gz_x500` model in the `default` world. The campus world was prepared later for display. The [camera bench](hardware.md) uses independent power and local storage. Its hardware items do not enter the airborne BOM. Physical acceptance requires a weighed configuration and measured power data.

[Five proposed configurations](aircraft.zh-CN.md) compare standard airframes, installed imaging options and supplier terms for a separate hardware trial. Each needs its own mass, power and operation record. The reported design endurance belongs to the competition calculation.

## Desktop carrier and fit review

[Carrier drawing and installation sequence](../hardware/README.md) · [A4 paper gauge](../hardware/B01-R1-fit.pdf) · [Printable STL](../hardware/B01-R1.stl) · [DXF](../hardware/B01-R1.dxf)

B01-R1 mounts the two boards side by side. It separates the first camera trial from the rail interface. Its 12-hole mesh is checked for matching hole centres, dimensions, closed edges, orientation and volume. I10 keeps the original rail design open. The 3.6 mm slot leaves 1.6 mm with the revised 2 mm plate. The specified 1 mm adjustment covers the thickness change. Confirm the starting position and usable stroke together before judging fit.

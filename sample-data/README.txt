这 3 张图只是让你马上试一下流程，不是正式数据，也不是杂草照片：

- 01-街景 / 02-街景：通用街景照片，YOLO 自带的 COCO 预训练权重能认出行人、
  小汽车、公交车之类，方便你看「预标注 → 删掉误检 → 保存」是怎么走的；
- 03-空白：纯色空白图，用来演示「确认无目标也保存一张空 txt」。

真正标杂草时换成杂草专用权重即可：点界面上的「浏览…」选训练好的 .pt，
或把 .pt 放到程序目录后在下拉框里填文件名。class_id 直接来自模型，
换权重不用改任何代码。

注意：工具会往图片目录里写 labels/ 和 .annotator/（标注与草稿），
重要数据请先复制一份再标。

图片来源与授权（随安装包分发）
--------------------------------
01-街景.jpg：纽约街景，Unsplash 照片，作者 Erik Heddema
  原图页：https://unsplash.com/photos/7qheceNIy7k
02-街景.jpg：伦敦 Piccadilly 街景，Unsplash 照片，作者 David Marcu
  原图页：https://unsplash.com/photos/7dwwcdv7wc4

- 许可：Unsplash License（https://unsplash.com/license）——可免费用于商业与
  非商业用途、可修改，不强制署名；本项目仍在此注明作者与原图页，便于核对。
- 取得方式：经 Lorem Picsum（https://picsum.photos）索引的 Unsplash 元数据定位
  并从其下载地址取得原图；下载日期 2026-12-07。
- 修改：仅做等比缩放（810x1080 / 1280x850）与 JPEG 重编码，未裁剪、未合成、
  未添加内容；导出时已去除 EXIF。
- 03-空白.png：本项目自制的纯色图。

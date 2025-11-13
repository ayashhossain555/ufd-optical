import ee

# Initialize
ee.Initialize(project='661921288479')

# Define ROI
roi = ee.Geometry.Rectangle([[68.1726, 27.5165], [68.2453, 27.5928]])

# Fetch images
collection = ee.ImageCollection('COPERNICUS/S2_SR_HARMONIZED') \
    .filterBounds(roi) \
    .filterDate('2022-08-15', '2022-09-05')

size = collection.size().getInfo()
print(f"\nTotal Sentinel-2 images found: {size}\n")

if size > 0:
    images = collection.toList(min(size, 15))
    
    print("Image Date       | Cloud Cover")
    print("-" * 35)
    
    for i in range(min(size, 15)):
        img = ee.Image(images.get(i))
        date = ee.Date(img.get('system:time_start')).format('YYYY-MM-dd').getInfo()
        cloud = img.get('CLOUDY_PIXEL_PERCENTAGE').getInfo()
        print(f"{date}     | {cloud:>6.2f}%")
else:
    print("No images found!")

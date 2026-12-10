import cv2
import numpy as np

MARGIN = 10
class ChartReader:
    def __init__(self,chart_img:cv2.Mat,axis_x,axis_y,bbox_x=None,bbox_y=None):
        self.chart_img = chart_img
        self.axis_x = axis_x[0]
        self.axis_y = axis_y[0]
        self.bbox_x = bbox_x
        self.bbox_y = bbox_y
        
    def cut_out_chart(self):
        """
        Cuts out the chart from the image using the provided axis coordinates.
        """
        self.cut_out_image = self.chart_img.copy()
        self.offset_x1, self.offset_x2 = int(self.bbox_x["x_min"]), int(self.bbox_x["x_max"])
        self.offset_y1, self.offset_y2 =  int(self.axis_y["positions"][-1]),int(self.bbox_x["y_min"] - MARGIN)
        self.cut_out_image = self.cut_out_image[self.offset_y1:self.offset_y2, self.offset_x1:self.offset_x2]
        cv2.imshow("Cut Out Chart", self.cut_out_image)
        cv2.waitKey(0)
    def skeletonize(self):
        """
        Converts the image to grayscale, applies Gaussian blur, and then performs Zhang.
        """
        self.skeletonized_image = self.cut_out_image.copy()
        gray = cv2.cvtColor(self.skeletonized_image, cv2.COLOR_BGR2GRAY)
        blurred = cv2.GaussianBlur(gray, (3, 3), 0)
        _, binary = cv2.threshold(blurred,130, 255, cv2.THRESH_BINARY_INV)
        skeleton = cv2.ximgproc.thinning(binary)
        cv2.imshow("Skeleton", skeleton)
        cv2.waitKey(0)
        self.skeletonized_image = skeleton
    def extract_data_points(self):
        """
        Extracts data points from the chart image and converts pixel coordinates to actual values.
        Uses axes interpretation data for accurate conversion.
        
        Args:
            axes_data: Dictionary containing horizontal_axes and vertical_axes data from JSON
            
        Returns:
            List of (x, y) data points representing the chart line
        """
        self.cut_out_chart()
        if not hasattr(self, 'skeletonized_image'):
            self.skeletonize()
        
        points = np.where(self.skeletonized_image > 0)
        pixel_points = list(zip(points[1], points[0]))  # (x, y) format
        
        pixel_points.sort(key=lambda p: p[0])
        
        data_points = []
        x_min_value = self.axis_x["range"]["min"]

        y_min_value = self.axis_y["range"]["min"]
        print(f"Y_min:{y_min_value}")
        current_x_pixel = -float('inf')
        for x_pixel, y_pixel in pixel_points:
            current_x_pixel = x_pixel
            x_pixel_adjusted = x_pixel - self.axis_x["positions"][0] +self.offset_x1
            if self.axis_x["is_logarithmic"]:

                x_data = x_min_value*((self.axis_x["logarithm_base"])*(1+x_pixel_adjusted / self.axis_x["pixel_step"]))* self.axis_x["scale_factor"]
            else:
                x_data = (x_min_value+(x_pixel_adjusted / self.axis_x["pixels_per_unit"]))/self.axis_x["scale_factor"] 
            y_max_pixel = self.chart_img.shape[0]
            y_pixel_adjusted = y_max_pixel -self.offset_y1 - self.axis_y["positions"][-1] - y_pixel 
            if self.axis_y["is_logarithmic"]:
                y_data = y_min_value*((self.axis_y["logarithm_base"])*(1+y_pixel_adjusted / self.axis_y["pixel_step"]))* self.axis_y["scale_factor"]
            else:
                y_data = (y_min_value +  (y_pixel_adjusted / self.axis_y["pixels_per_unit"]))/self.axis_y["scale_factor"]
            if y_data == -float('inf') or x_data == -float('inf') or y_data == float('inf') or x_data == float('inf'):
                continue
            data_points.append((round(x_data, 2), round(y_data, 2)))
        
        print(f"Extracted {len(data_points)} data points")
        print(f"Max X: {max(data_points, key=lambda p: p[0])[0]}, Min X: {min(data_points, key=lambda p: p[0])[0]}")
        print(f"Max Y: {max(data_points, key=lambda p: p[1])[1]}, Min Y: {min(data_points, key=lambda p: p[1])[1]}")
        self._visualize_data_points(pixel_points, data_points, self.axis_x, self.axis_y)
        return data_points


    def _visualize_data_points(self, pixel_points, data_points, x_axis, y_axis):
        """
        Visualizes extracted data points on the original image.
        
        Args:
            pixel_points: List of pixel coordinates [(x, y), ...]
            data_points: List of data values [(x, y), ...]
            x_axis: X-axis interpretation data
            y_axis: Y-axis interpretation data
        """
        visualization = self.chart_img.copy()
        
        for x_pixel, y_pixel in pixel_points:
            cv2.circle(visualization, (x_pixel + self.offset_x1, y_pixel + self.offset_y1),
                      1, (0, 0, 255), -1)
        
        for i, (x_data, y_data) in enumerate(data_points[::max(1, len(data_points)//10)]):
            idx = i * max(1, len(data_points)//10)
            x_pixel, y_pixel = pixel_points[idx]
            
            x_display = x_pixel + self.offset_x1
            y_display = y_pixel + self.offset_y1
            
            cv2.circle(visualization, (x_display, y_display), 5, (255, 0, 0), -1)
            
            cv2.putText(visualization, f"({x_data}, {y_data})", 
                        (x_display + 5, y_display - 5), 
                        cv2.FONT_HERSHEY_SIMPLEX, 0.4, (255, 0, 0), 1)
        
        cv2.imshow("Extracted Data Points", visualization)
        cv2.waitKey(0)

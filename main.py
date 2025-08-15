#This program is based on the 'Calculate the speed of the ISS using photos' tutorial on Raspberry Pi.

'''Relevant libraries are imported here.'''
from exif import Image
from datetime import datetime, timedelta
import time
import cv2
import math
from sigfig import round
from logzero import logger, logfile
from picamera import PiCamera
from orbit import ISS
import os

#Records the time at which the program has started running
start_time = datetime.now()

logfile('events.log')

'''
The file to record all important events as the program runs is created in the same directory as main.py.
'''

#create an instance of the PiCamera class
cam = PiCamera()

#set the resolution of the camera to 4056×3040 pixels
cam.resolution = (4056, 3040)

#function that converts a skyfield angle into an exif-appropriate representation (positive rationals)
def convert(angle):
    sign, degrees, minutes, seconds = angle.signed_dms()
    exif_angle = f'{degrees:.0f}/1,{minutes:.0f}/1,{seconds*10:.0f}/10'
    return sign < 0, exif_angle

'''
CONVERT FUNCTION

This function takes in any given angle as an argument.
The signed_dms() method from the 'Skyfield' library is used to decompose the angle into its sign, degrees, minutes, and seconds components.
The decomposed angle is stored in a format suitable for Exif metadata, as a string.
A tuple is returned. The angle is signed if negative (true) and unsigned if positive (false), and has an exif-appropriate representation as a string.
'''

#function to calculate the distance between two points using latitude and longitude angles-  using the Haversine formula
def haversine_formula(lat1, lon1, lat2, lon2):
    R = 6371  # Approximate adius of the Earth in kilometers
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = math.sin(dlat / 2) ** 2 + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(dlon / 2) ** 2
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    distance = R * c
    return distance

'''
HAVERSINE_FORMULA FUNCTION

This function takes in latitudinal and longitudinal angles for both image[i] and image[i+1].
The approximate radius of the Earth is stored in a constant, 'R'.
The changle in latitude (dlat) is calculated, using the 'radians' method from the math module to convert the angle unit to radians.
The same is done for longitude.
The Haversine formula is applied. This formula is used for calculating the distance between two points on the surface of the Earth, given their latitudes and longitudes.

Part of this operation is performed within a variable called 'a', in which the change in latitude divided by 2 is squared, and the sine function is performed on that angle using the math module.
This value is added to the cosine of the lat1 angle. This is then multiplied by a similar operation, in which the cosine of lat2 is multiplied by the power of the sine of the changle in longitude divided by 2.

The latter part of this operation is carried out within a variable, 'c', where 2 multiplied by the arctangent of the square root of 'a', divided by the square root of 1-'a'.
The final distance (based on the curvature of the Earth) is calculated by multiplying the radius of the Earh by the final intermediate value.

The value for distance is returned.
'''
def capture_images():
    
    image_array = []
    
    #creates an instance of the ISS class
    iss = ISS()
    
    for i in range(10):
        
        logger.info("Capturing images for array.")

        try:
            filename = f"image{i}.jpg"
            
            # Use `camera` to capture an `image` file with lat/long Exif data
            point = iss.coordinates()
            #gets coordinates of the latitude and longitude angles
            lat, lon = point.latitude.degrees, point.longitude.degrees
 
            # Convert the latitude and longitude to Exif-appropriate representations
            south, exif_latitude = convert(point.latitude)
            west, exif_longitude = convert(point.longitude)
            
                # Set the Exif tags specifying the current location
            cam.exif_tags['GPS.GPSLatitude'] = exif_latitude
            cam.exif_tags['GPS.GPSLatitudeRef'] = "S" if south else "N"
            cam.exif_tags['GPS.GPSLongitude'] = exif_longitude
            cam.exif_tags['GPS.GPSLongitudeRef'] = "W" if west else "E"
            
            capture_start_time = datetime.now()
            cam.capture(filename)
            capture_end_time = datetime.now()
            #stores time taken for the image to be written to the disk
            write_to_disk_time = (capture_end_time - capture_start_time).seconds
            logger.info(f"Time taken to capture and save {filename}: {write_to_disk_time} seconds")
            image_array.append((filename, lat, lon, write_to_disk_time))
            
        except Exception as e:
            logger.error(f"Error while capturing {filename}: {e}")
            
    return image_array

'''
CAPTURE_IMAGES FUNCTION

An empty array to store images and their data, called 'image_array' is created.
An instance of the ISS class (from the Skyfield library) is created to obtain the data needed from the International Space Station.
A for loop to take each image and store their data starts, and iterates 10 times (to take 10 images for each set of calculations in speed_for_sets).

The filename of each image is created with the following format, for e.g., 'image0.jpg'. Each image is in JPEG format.
The coordinates of the ISS location (for each respective image) is stored in a variable, 'point'.
The coordinates of the latitude and longitude angles is fetched and stroed as 'lat' and 'lon'. These values are then converted into Exif-appropriate representations, using the 'convert' function.
Exif tags specifying each of their current locations are set.


The time just before images are captured and just after they are written to the disk is recorded to help obtain a more accurate value for the time difference between each consecutive pair of images.

The time just before each image starts to be captured is recorded.
The picamera library uses the Picamera to take an image, from the ISS, with the given filename.
The time just after each image is written to the disk is recorded.
These values are used to calculate the 'write_to_disk_time', which will be used to enhance the accuracy of calculations involving time intervals between images, by taking into account the actual time taken for each image to be written to the disk.

The event of the amount of time taken for each image to be written to the disk is logged into 'events.log'.
The filename, latitude, longitude, and write_to_disk time is appended to the image_array tuple for each respective image.

In case this operation fails, the exception is caught and logged into events.log.

The image_array with all of its data is returned.
'''

#calculates the accurate distance between the locations of two adjacent photos taken, taking curvature of the earth into consideration, using harversine formula function
def calculate_curve_distances(image_array):
    haversine_distances = []
    for i in range(len(image_array) - 1):
        lat1, lon1 = image_array[i][1], image_array[i][2]
        lat2, lon2 = image_array[i + 1][1], image_array[i + 1][2]
        curve_distance = haversine_formula(lat1, lon1, lat2, lon2)
        haversine_distances.append(curve_distance)
        
    return haversine_distances

'''
CALCULATE_CURVE_DISTANCE FUNCTION

An empty array is created to store each distance calculated using the haversine_formula function.
This is executed using a for loop that iterates for every image in the image_array.
The latitude and longitude angles for the first and second images being handled with in each iteration are fetched based on their image index.
The haversine formula is applied to each of these angles, which are taken in as parameters by the function, and the distance calculated is stroed in a variable called 'curve_distance'.
This calculated value of the distance (which takes into account the curvature of the Earth as it uses the haversine formula) is appended to the haversine_distances array.

The array is returned.
'''


#function to find the time the photos were taken
def get_time(image):
    logger.info("Getting time the photos were taken")
    
    try:
        with open(image, 'rb') as image_file:
            img = Image(image_file)
            time_str = img.get('datetime_original')
            time = datetime.strptime(time_str, '%Y:%m:%d %H:%M:%S')
            
        return time

    except Exception as e:
        logger.error(f"Error while processing image {image}: {e}")
        return None


'''
GET_TIME FUNCTION

This function takes the path of the image as a parameter.
It then logs the event to 'events.log'.
The image file is opened in binary mode ('rb') and creates an image object 'img', using the 'Image' class from the exif library.
It attempts to extract the original datetime information from the image's metadata.

If datetime information is successfully retrieved, the 'time_str' string is converted into a 'datetime' object using the 'strptime' method.
The format '%Y:%m:%d %H:%M:%S' represents the format of the datetime string.
If processing the image fails, the function catches the exception, and logs an error message.
In that case, the function would return 'None'.
'''


#function to find the time difference between images in array
def get_time_differences(image_array, write_to_disk_time):

    logger.info("Getting time difference between images in array")

    time_differences = []

    for i in range(len(image_array)- 1):

        try:
            write_to_disk_time = [filename[1] for filename in image_array]
            
            logger.info(f"Time difference function: Loop number {i+1} started")
            time_1 = get_time(image_array[i][0]) - timedelta(seconds=write_to_disk_time[i])
            time_2 = get_time(image_array[i + 1][0]) - timedelta(seconds=write_to_disk_time[i + 1])


            if time_1 and time_2:
                
                time_difference = (time_2 - time_1).seconds

                time_differences.append(time_difference)

        except Exception as e:

            logger.error(f"Error while calculating time difference: {e}")

    return time_differences

'''
GET_TIME_DIFFERENCES FUNCTION

This function takes the array of images and the write_to_disk time as parameters.
The event is logged onto 'events.py'.

An empty list called 'time_differences' is created, to store the time differences between images.
This 'for' loop iterates from the number of images in the array, to the second-last element.
Each iteration is logged into 'events.log'.

For each iteration, the write_to_disk_time for each image in the array is retrieved and stored in the variable of the same name.
The 'get_time' function is used to retrieve datetime information ('time_1' and 'time_2') for one image, and then the next.
The write_to_disk_time for each respective image is subtracted from the time retrieved, so that time_1 and time_2 are stored as the actual time the image was captured rather than the time it was written to the disk. On average, this is a difference of around 12-18 seconds.

An 'if' statement checks if both times exist with valid values.
If they do, the time difference between those two images is stored in the variable 'time_difference', in seconds.
Each time difference in the iteration is inserted in the 'time_differences' list.
If getting the respective times fails, the function catches the exception, logs and error message, and continues to the next iteration.
When the loop is complete, the function returns the list of time differences.
'''


#function that converts images in array to OpenCV objects
def convert_to_cv(image_array):
    logger.info("Converting images to OpenCV objects")

    image_objects = [cv2.imread(filename, 0) for filename, _, _, _ in image_array]

    return image_objects

'''
CONVERT_TO_CV FUNCTION

This function takes the image array as a parameter.
The event is logged into 'events.log'.
The 'cv2.imread' function from OpenCV reads the image file, taking 'image' and '0' as arguments.
The 'image' argument is the path of the image being read, whilst '0' means the image should be read as grayscale.
The 'for' loop enables this conversion to OpenCV format to happen for every image in the array.
The grayscale image objects are returned.
'''

#function to find the keypoints and descriptors for images in array
def calculate_features(image_objects, feature_number):
    logger.info("Finding keypoints and descriptors for images in array")
    orb = cv2.ORB_create(nfeatures = feature_number)
    keypoints_list, descriptors_list = [], []

    for image_object in image_objects:

        logger.info(f"Keypoints & descriptors function: Loop number {image_object + 1} started")
        
        keypoints, descriptors = orb.detectAndCompute(image_object, None)

        keypoints_list.append(keypoints)
        descriptors_list.append(descriptors)

    return keypoints_list, descriptors_list

'''
CALCULATE_FEATURES FUNCTION

This function takes 'image_objects' and 'feature_number' as parameters.
The event is logged into 'events.log'.
An ORB feature detector is created, with a number of features defined by feature_number.
Empty lists are created for keypoints and descriptors.

A 'for' loop is set to iterate for every image object in the list of image objects.
Each iteraton is logged into 'events.log'.
The 'detectAndCompute' method is used to detect keypoints and calculate descriptors for the current image.
The keypoints and descriptors for each image is inserted in their respective lists.
The function returns the final lists for keypoints and descriptors.
'''

#function that takes sets of descriptors and find matches by brute force
def calculate_matches(descriptors_list):
    logger.info("Finding matches by brute force")
    brute_force = cv2.BFMatcher(cv2.NORM_HAMMING, crossCheck=True)
    matches_list = [brute_force.match(descriptors_list[i], descriptors_list[i + 1]) for i in range(len(descriptors_list) - 1)]
    sorted_matches_list = [sorted(matches, key=lambda x: x.distance) for matches in matches_list]
    return sorted_matches_list


'''
CALCULATE_MATCHES FUNCTION

This function takes the list of descriptors as a parameter.
The event is logged into 'events.log'.

A brute-force matcher is created using the Hamming distance as the matching metric, and cross-checking is enabled.
The brute-force matcher is used to find matches between descriptors for every pait.
Matches found in each pair are sorted in chronological order based on their distances.
The function returns the list of sorted matches for each pair of images.
'''

#function to display matching features
def display_matches(image_objects, keypoints_list, matches_list):

    logger.info("Displaying matching features")

    for i in range(len(image_objects) - 1):

        logger.info(f"Matching features function: Loop number {i+1} started")

        match_img = cv2.drawMatches(image_objects[i], keypoints_list[i], image_objects[i + 1], keypoints_list[i + 1], matches_list[i][:100], None)
        resize = cv2.resize(match_img, (1600, 600), interpolation=cv2.INTER_AREA)
        cv2.imshow(f'matches_{i}', resize)
        cv2.waitKey(0)
        cv2.destroyWindow(f'matches_{i}')


'''
DISPLAY_MATCHES FUNCTION

This function is only called when testing the program.
The function takes the image objects, the keypoints list and matches list as parameters.
The event is logged into 'event.log'.

A 'for' loop iterates through pairs of consecutive images until the second last image.
Each iteration in the loop is logged into 'events.log'.
The variable 'match_img' stores the first *100* matches between keypoints in adjacent images using OpenCV's 'drawMatches' function.
The displayed image is resized to smaller dimensions using OpenCV's 'resize' function.
Images are displayed based on the loop index.
It waits for a function until a key is pressed, before proceeding to the next iteraton.
The window is then destroyed.
'''

#function that finds matching coordinates
def find_matching_coordinates(keypoints_list, matches_list):

    logger.info("Finding matching coordinates")
    coordinates_list_1 = []
    coordinates_list_2 = []
    
    #fetches coordinates of each match
    for i in range(len(keypoints_list) - 1):
        logger.info(f"Matching coordinates function: Loop number {i+1} started")
        coordinates_1 = []
        coordinates_2 = []
        
        try:
            for match in matches_list[i]:
                image_1_idx = match.queryIdx
                image_2_idx = match.trainIdx
                
                if image_1_idx and image_2_idx:

                    (x1, y1) = keypoints_list[i][image_1_idx].pt
                    (x2, y2) = keypoints_list[i + 1][image_2_idx].pt

                    coordinates_1.append((x1,y1))
                    coordinates_2.append((x2,y2))
                    
        except Exception as e:
            logger.error(f"Error while fetching coordinates for each match: {e}")

        coordinates_list_1.append(coordinates_1)
        coordinates_list_2.append(coordinates_2)

    return coordinates_list_1, coordinates_list_2

'''
FIND_MATCHING_COORDINATES FUNCTION

This function takes the keypoints list and matches list as parameters.
The event is logged into 'events.log'.
Empty coordinates lists (coordinates_list_n) are created for storing sets of matching coordinates for each match.

A 'for' loop iterates for every set of keypoints in the keypoints list.
Each iteration of the loop is recorded into the logfile.
Empty lists (coordinates_n) are created for storing coordinates of each match.
A nested for loop iterates for every match in the list of matches, for the current pair of images.
For each match, the indexes of the keypoints for the images being compared are extracted.

An 'if' statement checks if the indexes exist with valid values.
The x and y coordinates of the keypoints in the current match are retrieved from the 'keypoints_list' for each respective image.
The respective x and y coordinates are inserted in the 'coordinates_n' lists.
If the image index values are invalid or any other exception occurs, and error message is logged.
The lists of coordinates for the current pair of images are added to their corresponding lists, for each pair of adjacent images in the loop.
'''

#function that calculates the mean distance between matching coordinates
def calculate_mean_distance(coordinates_list_1, coordinates_list_2):
    
    logger.info("Calculating mean distance between coordinates")
    all_distances_list = []

    for i in range(len(coordinates_list_1)):

        logger.info(f"Mean distance function: Loop number {i+1} started")
        merged_coordinates = list(zip(coordinates_list_1[i], coordinates_list_2[i]))
        image_pair_distances = []

        try:

            for c1, c2 in merged_coordinates:
                
                x_difference = c1[0] - c2[0]
                y_difference = c1[1] - c2[1]

                distance = math.hypot(x_difference, y_difference)
                image_pair_distances.append(distance)
                
            average_distance = sum(image_pair_distances) / len(image_pair_distances)
            all_distances_list.append(average_distance)

        except Exception as e:

            logger.Error(f"Error while calculating mean distance: {e}")
            
    return all_distances_list

'''
CALCULATE_MEAN_DISTANCE FUNCTION

This function takes in 'coordinates_list_1' and 'coordinates_list_2' as parameters.
The event is logged into 'events.log'.
An empty list to store all calculated mean distances is created.

A 'for' loop iterates for every set of matching coordinates in 'coordinates_list_1'.
Each iteration is logged into 'events.log'.
Coordinates from both coordinates lists are merged into pairs - 'merged_coordinates'.
An empty list to store distances for the current pair is created.

A 'for' loop iterates for every coordinate pair in the 'merged_coordinates' list.
The difference in the x-values and y-values is calculated for each of these coordinate pairs.
The math.hypot function is used to calculate the distance between the current coordinate pair using the Pythagorean theorem.
This calculated distance is added to the 'image_pair_distances' list, for every iteration in the loop.

Then, outside of the nested loop,the mean average distance is calculated for every pair of coordinates, by dividing the sum of all distances between image pairs by the number of image pairs.
Each mean average distance is added to the list containing all distances.
In case this fails, the exception is caught and logged into 'events.log', and moves on to the next iteration.
Once this process is complete, the function returns the list of all calculated mean distances.
'''

#calculate mean speed of ISS
def calculate_speed_in_kmps(average_feature_distance, haversine_distances, GSD, time_differences):

    logger.info("Calculating speed in kilometers per second")
    GSD = 12648
    speeds = []

    try:

        for distance, curve_distance, time in zip(average_feature_distance, haversine_distances, time_differences):
            
            curve_weight = 0.4
            feat_weight = 0.6
            
            if time == 0:
                continue
            
            #calculates speed based on the latitudinal and longitudinal data
            curve_speed = curve_distance / time
            
            #calculates speed based on data from the feature detection algorithm
            feat_speed = distance * GSD / 100000 / time
            
            #calculates the weighted mean based on the curve_speed (lat/lon data) and the feat_speed (ORB feature detection data)
            speed = ( (curve_speed * curve_weight) + (feat_speed * feat_weight) ) / ( curve_weight + feat_weight )
            
            speeds.append(speed)
            
    except Exception as e:
        logger.error(f"Error while calculating the mean speed of the ISS: {e}")

    #calculate mean average of all speeds in array
    mean_speed = sum(speeds) / len(speeds) if len(speeds) > 0 else 0.0 
    return mean_speed

'''
CALCULATE_MEAN_SPEED_IN_KMPS

This function takes in the average feature distance, ground sampling distance and time differences as parameters.
The event is recorded in the logfile.
The GSD is set to 12648, as the images taken by the Astro Pi Camera sensor are in full resolution.
An empty list to store every speed calculated is created.

The program attempts to calculate each speed for distance, curve_distance & time values in each average feature distance, haversine distance and time difference.
This final speed value for each set of 10 images will be based on a weighted mean of the speed based on:
 -Distances calculated by the haversine formula function (given a weight of 0.4)
 -Distances calculated using the ORB feature detection algorithm. (given a weight of 0.6)
 
This way, the algorithm takes into account the curvature of the Earth and the angle at which the ISS rotates into the speed calculation algorithm.

The statement 'if time==0: > continue ' ensures that the time interval is greater than 0 to ensure that any values passed for time are valid, to prevent any errors involving division by 0.

This calculation of speed uses the mathematical formula of speed = distance / time.
The feature distance in pixels is multiplied by the GSD for the unit conversion into metres.
This is divided by 100000, as the final unit should be kilometers per second.

Each calculated speed in the count-controlled loop is inserted into the 'speeds' array.
In case of an exception, the error is logged into 'events.log' and the function moves on to the next iteration.
Finally, we use the values from our 'speeds' array to calculate the mean average speed.
If for any reason the function fails to store values in the speeds array, the function will return 0.
Otherwise, the function returns the mean speed.
'''

def delete_image_files(directory):
    absolute_path = os.path.abspath(directory)
    for filename in os.listdir(absolute_path):
        if filename.endswith(".jpg"):
            file_path = os.path.join(absolute_path, filename)
            os.remove(file_path)
            
'''
DELETE_IMAGE_FILES

This function takes in the directory (of the program itself) as a parameter.
A variable holds the absolute path of the directory where the image files are located, obtained using the os.path.abspath() function (from the os module).
A for loop iterates for every image file in the directory.
If the filename ends with 'jpg', (meaning that it is a JPG file), the absolute_path and filename are combined into a file_path using the os.path.join() function.
These files are removed using the os.remove method, which ultimately deletes all image files from the directory of the program.
'''
            
#array to store all mean speeds (calculated for every set) in the program
all_mean_speeds = []

def speed_for_sets():
    
    try:
        #gets the write to disk time for each image in the array
        write_to_disk_time = image_array[0][1]
        
        #get time difference between images
        time_difference = get_time_differences(image_array, write_to_disk_time)

        #create openCV image objects
        image_objects = convert_to_cv(image_array)

        #get keypoints and descriptors
        keypoints_list, descriptors_list = calculate_features(image_objects, 1000)

        #match descriptors
        matches_list = calculate_matches(descriptors_list)

        #display matches - comment out for final use
        #display_matches(image_objects, keypoints_list, matches_list)

        #returns matching coordinates
        coordinates_list_1, coordinates_list_2 = find_matching_coordinates(keypoints_list, matches_list)

        #return average distance from matching features in images
        average_feature_distance = calculate_mean_distance(coordinates_list_1, coordinates_list_2)
        
        #return average distance from haversine formula 
        haversine_distances = calculate_curve_distances(image_array)

        #return average speed
        mean_speed = calculate_speed_in_kmps(average_feature_distance, haversine_distances, 12648, time_difference)
        
        #adds the mean average speed calculated to the all_mean_speeds array
        all_mean_speeds.append(mean_speed)
        
    except Exception as e:
        logger.error(f"An unexpected error has occurred: {e}")
        
    
'''
SPEED_FOR_SETS FUNCTION

This function is responsible for the every function call needed to carry out the main process of the program - calculate the mean speed of the ISS, based on a set of 10 images.
'''

#loop lasts for 7 minutes
while (datetime.now() - start_time).total_seconds() < (420):
    image_array = capture_images()
    speed_for_sets()
    if ((datetime.now() - start_time).total_seconds()) < (420):
        time.sleep(20)
    
else:
    cam.close()
    logger.info("Calculating final mean speed")
    final_mean_speed = sum(all_mean_speeds) / len(all_mean_speeds) if all_mean_speeds else 0.0

    #rounds average speed to 5 significant figures
    round_speed = round(final_mean_speed, 5)

    #creates text file with speed
    print(round_speed)
    file = open('result.txt', 'w', buffering=1)
    file.write(str(round_speed))
    print("Data written to", file)
    file.close()
    
    try:
        current_directory = os.getcwd()
        delete_image_files(current_directory)
    except Exception as e:
        logger.error(f"An unexpected error has occurred: {e}")
        
    exit()
        
'''
A while loop is set to make the program run for around 7 minutes (as it takes approximately 200 seconds for a set of 10 images to be captured, and the program sleeps between iterations).
The capture_images() function is called, and the values it returns are assigned to the image_array.
The speed_for_sets() function (that is responsible for calling all other functions per iteration) is called.
An if statement checks that the elapsed time is below 7 minutes to ensure that the program does not sleep for 20 seconds on the final iteration of speed_for_sets().

After the elapsed time has passed, the camera closes.
The final value for the mean speed of the ISS is calculated by dividing the sum of values in the all_mean_speeds array by the number of elements in the array. If the values in all_mean_speeds are invalid for any reason, the variable is set as 0.0 instead.
This value is rounded to 5 significant figures.

For demonstration purposes, we print out the rounded value for mean speed.
A text file called 'result.txt' within the root directory is created in 'write' mode, with buffering enabled.
The value held in round_speed is written to the 'result.txt'.
A print statement confirms that the data has been written to the file.
The file is closed.

At the very end of this process, the current directory of the program itself is retrieved using os.getcwd() (using the os module).
The delete_image_files function is used to delete all images in the current directory.

In case this fails, the exception is caught and logged into the events logfile.

The program exits.
'''


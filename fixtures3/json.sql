USE `synthetic`;
CREATE TABLE `j` (`id` int, `doc` json, `note` varchar(50) COLLATE utf8mb4_general_ci) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
INSERT INTO `j` VALUES (1,'{"email":"zed@example.test","n":1}','NULL'),(2,'null',''),(3,NULL,'x'),(4,'""','y'),(5,'[1,"two",true]','z');

USE `synthetic`;
CREATE TABLE `t` (`id` int, `code` varchar(50) COLLATE utf8mb4_general_ci) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
INSERT INTO `t` VALUES (0,'a'),(1,'A'),(2,'a '),(3,'a\t');

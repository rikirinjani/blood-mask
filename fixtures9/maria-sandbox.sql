/*M!999999\- enable the sandbox mode */ 
USE `synthetic`;
CREATE TABLE `t` (`id` int, `name` varchar(100) COLLATE utf8mb4_general_ci, `note` text COLLATE utf8mb4_general_ci) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
INSERT INTO `t` VALUES (1,'Bob Example','x');
